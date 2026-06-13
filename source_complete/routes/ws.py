import asyncio
import base64
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from services.task_manager import task_manager
from logger import logger

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    await task_manager.connect(task_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        task_manager.disconnect(task_id, websocket)


@router.websocket("/ws/voice/{session_id}")
async def voice_websocket(websocket: WebSocket, session_id: str):
    """Real-time voice conversation WebSocket.

    Client sends: binary audio chunks (WAV/PCM)
    Server sends: JSON messages with format:
      {"type": "transcript", "text": "..."}       — STT result
      {"type": "response_text", "text": "..."}    — LLM response text
      {"type": "audio", "data": "<base64 wav>"}   — TTS audio chunk
      {"type": "error", "message": "..."}         — Error
      {"type": "done"}                             — Turn complete
    """
    from services.voice_service import get_voice_service

    await websocket.accept()
    voice = get_voice_service()
    session = await voice.create_session(session_id)

    try:
        while True:
            # Receive binary audio data
            data = await websocket.receive()

            if "bytes" in data:
                audio_bytes = data["bytes"]
                session.add_audio(audio_bytes)

                # STT
                try:
                    transcript = await voice.transcribe(audio_bytes)
                    await websocket.send_json({"type": "transcript", "text": transcript})
                except Exception as e:
                    await websocket.send_json({"type": "error", "message": f"STT failed: {e}"})
                    continue

                if not transcript.strip():
                    continue

                # LLM (streaming text)
                response_text = await voice._llm_chat(transcript, session_id)
                await websocket.send_json({"type": "response_text", "text": response_text})

                # TTS (streaming audio chunks)
                async for audio_chunk in voice.stream_voice_response(response_text):
                    await websocket.send_json({
                        "type": "audio",
                        "data": base64.b64encode(audio_chunk).decode(),
                    })

                await websocket.send_json({"type": "done"})

            elif "text" in data:
                # Text command (e.g., "stop", "pause")
                msg = json.loads(data["text"])
                if msg.get("command") == "stop":
                    break

    except WebSocketDisconnect:
        logger.info(f"[Voice WS] Client disconnected: {session_id}")
    except Exception as e:
        logger.error(f"[Voice WS] Error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        await voice.close_session(session_id)
