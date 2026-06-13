"""
Agent X - Voice Conversation Service
Real-time voice chat: audio in → STT → LLM → TTS → audio out

Supports:
- Streaming WebSocket audio input
- Real-time STT (Whisper API / DashScope)
- Incremental LLM response
- Streaming TTS output
- Conversation session management
"""
from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import tempfile
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncGenerator, Optional

from logger import logger


@dataclass
class VoiceSession:
    """A single voice conversation session."""
    session_id: str
    started_at: float = field(default_factory=time.time)
    audio_chunks: list[bytes] = field(default_factory=list)
    transcript: str = ""
    llm_response: str = ""
    audio_response: bytes = b""
    is_active: bool = True

    def add_audio(self, chunk: bytes):
        self.audio_chunks.append(chunk)

    def get_combined_audio(self) -> bytes:
        return b"".join(self.audio_chunks)


class VoiceService:
    """Manages voice conversation sessions and audio processing."""

    def __init__(self):
        self._sessions: dict[str, VoiceSession] = {}
        self._lock = asyncio.Lock()

    async def create_session(self, session_id: str) -> VoiceSession:
        async with self._lock:
            session = VoiceSession(session_id=session_id)
            self._sessions[session_id] = session
            logger.info(f"[Voice] Session created: {session_id}")
            return session

    async def get_session(self, session_id: str) -> VoiceSession | None:
        return self._sessions.get(session_id)

    async def close_session(self, session_id: str):
        async with self._lock:
            session = self._sessions.pop(session_id, None)
            if session:
                session.is_active = False
                logger.info(f"[Voice] Session closed: {session_id}, "
                           f"audio={len(session.audio_chunks)} chunks, "
                           f"transcript='{session.transcript[:50]}...'")

    # ── STT: Speech to Text ──

    async def transcribe(self, audio_data: bytes, format: str = "wav") -> str:
        """Convert audio bytes to text using available STT provider."""
        # Try OpenAI Whisper API first
        api_key = os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
        if api_key:
            try:
                return await self._transcribe_openai(audio_data, api_key, format)
            except Exception as e:
                logger.warning(f"[Voice] OpenAI STT failed: {e}")

        # Try local whisper
        try:
            return await self._transcribe_local(audio_data, format)
        except Exception as e:
            logger.error(f"[Voice] Local STT failed: {e}")
            raise RuntimeError("No STT provider available. Install openai-whisper or set OPENAI_API_KEY.")

    async def _transcribe_openai(self, audio_data: bytes, api_key: str, format: str) -> str:
        import httpx

        # Save to temp file (OpenAI API requires a file)
        with tempfile.NamedTemporaryFile(suffix=f".{format}", delete=False) as f:
            f.write(audio_data)
            tmp_path = f.name

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                with open(tmp_path, "rb") as f:
                    resp = await client.post(
                        "https://api.openai.com/v1/audio/transcriptions",
                        headers={"Authorization": f"Bearer {api_key}"},
                        files={"file": (f"audio.{format}", f, f"audio/{format}")},
                        data={"model": "whisper-1", "language": "zh"},
                    )
                resp.raise_for_status()
                return resp.json().get("text", "")
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    async def _transcribe_local(self, audio_data: bytes, format: str) -> str:
        try:
            import whisper
            model = whisper.load_model("base")  # tiny/base/small/medium/large

            with tempfile.NamedTemporaryFile(suffix=f".{format}", delete=False) as f:
                f.write(audio_data)
                tmp_path = f.name

            try:
                result = model.transcribe(tmp_path, language="zh")
                return result.get("text", "")
            finally:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
        except ImportError:
            raise ImportError("openai-whisper not installed. Run: pip install openai-whisper")

    # ── TTS: Text to Speech ──

    async def synthesize(self, text: str, voice: str = "alloy") -> bytes:
        """Convert text to audio bytes."""
        api_key = os.getenv("OPENAI_API_KEY")
        if api_key:
            try:
                return await self._synthesize_openai(text, api_key, voice)
            except Exception as e:
                logger.warning(f"[Voice] OpenAI TTS failed: {e}")

        # Local fallback
        try:
            return await self._synthesize_local(text)
        except Exception as e:
            logger.error(f"[Voice] Local TTS failed: {e}")
            raise RuntimeError("No TTS provider available.")

    async def _synthesize_openai(self, text: str, api_key: str, voice: str) -> bytes:
        import httpx
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/audio/speech",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "tts-1", "input": text, "voice": voice, "response_format": "wav"},
            )
            resp.raise_for_status()
            return resp.content

    async def _synthesize_local(self, text: str) -> bytes:
        try:
            import pyttsx3
            import tempfile

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                tmp_path = f.name

            engine = pyttsx3.init()
            engine.save_to_file(text, tmp_path)
            engine.runAndWait()

            audio = Path(tmp_path).read_bytes()
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            return audio
        except ImportError:
            raise ImportError("pyttsx3 not installed. Run: pip install pyttsx3")

    # ── Full voice conversation pipeline ──

    async def voice_chat(
        self,
        audio_input: bytes,
        session_id: str = "",
        voice: str = "alloy",
    ) -> dict:
        """Complete voice conversation turn: audio → text → LLM → audio."""
        session = await self.get_session(session_id)
        if not session:
            session = await self.create_session(session_id or f"voice_{int(time.time())}")

        # Step 1: STT
        transcript = await self.transcribe(audio_input)
        session.transcript = transcript

        # Step 2: LLM
        response_text = await self._llm_chat(transcript, session_id)

        # Step 3: TTS
        audio_response = await self.synthesize(response_text, voice=voice)

        session.llm_response = response_text
        session.audio_response = audio_response

        return {
            "session_id": session.session_id,
            "transcript": transcript,
            "response_text": response_text,
            "audio_base64": base64.b64encode(audio_response).decode(),
            "audio_format": "wav",
        }

    async def _llm_chat(self, user_text: str, session_id: str) -> str:
        """Quick LLM chat optimized for voice (shorter responses)."""
        try:
            from services.llm import llm_router

            voice_prompt = (
                "You are a voice assistant. Keep responses concise (under 50 words). "
                "Speak naturally, use spoken language style. No markdown formatting."
            )
            result = ""
            async for chunk in llm_router.chat(
                messages=[
                    {"role": "system", "content": voice_prompt},
                    {"role": "user", "content": user_text},
                ],
                model_config={},
                stream=True,
            ):
                data = json.loads(chunk)
                if "content" in data:
                    result += data["content"]
            return result.strip() or "抱歉，我没有理解您的问题，请再说一遍。"
        except Exception as e:
            logger.error(f"[Voice] LLM chat failed: {e}")
            return "语音助手暂时不可用，请稍后重试。"

    # ── Streaming voice response (for WebSocket) ──

    async def stream_voice_response(
        self,
        text: str,
    ) -> AsyncGenerator[bytes, None]:
        """Stream TTS audio chunks as they're generated."""
        # For OpenAI TTS, the response is not truly streamable at audio level,
        # so we split text into sentences and synthesize each
        sentences = [s.strip() for s in text.replace("！", "。").replace("？", "。").split("。") if s.strip()]
        if not sentences:
            sentences = [text]

        for sentence in sentences:
            try:
                audio = await self.synthesize(sentence)
                yield audio
                await asyncio.sleep(0.1)  # Natural pause between sentences
            except Exception as e:
                logger.error(f"[Voice] Stream TTS error: {e}")
                break


# ── Global singleton ──

_voice_service: Optional[VoiceService] = None


def get_voice_service() -> VoiceService:
    global _voice_service
    if _voice_service is None:
        _voice_service = VoiceService()
    return _voice_service
