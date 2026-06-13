"""
Agent X - 语音转文字服务 (STT)
使用 OpenAI Whisper API 或本地 whisper 模型
"""
import os
import tempfile
from pathlib import Path
from logger import logger

async def speech_to_text(
    audio_path: str,
    language: str = "zh",
    model: str = "whisper-1",
) -> dict:
    """将音频文件转为文字"""
    try:
        import httpx
    except ImportError:
        return {"error": "httpx 未安装", "status": "error"}
    
    if not os.path.exists(audio_path):
        return {"error": f"音频文件不存在: {audio_path}", "status": "error"}
    
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        # Try local whisper
        return await _local_whisper(audio_path, language)
    
    try:
        return await _api_whisper(audio_path, api_key, language, model)
    except Exception as e:
        logger.error(f"API STT failed, trying local: {e}")
        return await _local_whisper(audio_path, language)

async def _api_whisper(audio_path, api_key, language, model):
    import httpx
    
    use_dashscope = "DASHSCOPE_API_KEY" in os.environ
    url = (
        "https://dashscope.aliyuncs.com/api/v1/services/audio/asr/transcription"
        if use_dashscope
        else "https://api.openai.com/v1/audio/transcriptions"
    )
    
    with open(audio_path, "rb") as f:
        audio_data = f.read()
    
    ext = Path(audio_path).suffix.lstrip(".")
    if not ext:
        ext = "wav"
    
    async with httpx.AsyncClient(timeout=120) as client:
        if use_dashscope:
            # DashScope uses JSON body with base64
            import base64
            b64 = base64.b64encode(audio_data).decode()
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model or "paraformer-v2",
                    "input": {"audio": b64},
                    "parameters": {"language_hints": [language]},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data.get("output", {}).get("text", "")
        else:
            # OpenAI uses multipart
            files = {
                "file": (f"audio.{ext}", audio_data),
                "model": (None, model),
            }
            if language:
                files["language"] = (None, language)
            resp = await client.post(url, headers={"Authorization": f"Bearer {api_key}"}, files=files)
            resp.raise_for_status()
            data = resp.json()
            text = data.get("text", "")
    
    return {
        "status": "transcribed",
        "text": text,
        "language": language,
        "model": model,
    }

async def _local_whisper(audio_path, language):
    """使用本地 openai-whisper 模型"""
    try:
        import whisper
    except ImportError:
        return {
            "error": "无 API Key 且本地 whisper 未安装。请安装: pip install openai-whisper 或配置 OPENAI_API_KEY",
            "status": "error",
        }
    
    try:
        model = whisper.load_model("base")
        result = model.transcribe(audio_path, language=language or None)
        return {
            "status": "transcribed",
            "text": result.get("text", ""),
            "language": result.get("language", language),
            "segments": result.get("segments", [])[:5],
        }
    except Exception as e:
        return {"error": f"本地 whisper 错误: {e}", "status": "error"}

async def record_audio(duration: float = 5.0, save_path: str | None = None) -> dict:
    """录制音频（使用 sounddevice）"""
    try:
        import sounddevice as sd
        import soundfile as sf
    except ImportError:
        return {"error": "sounddevice 未安装，请执行: pip install sounddevice soundfile", "status": "error"}
    
    if not save_path:
        save_path = os.path.join(tempfile.gettempdir(), f"recording_{int(__import__('time').time())}.wav")
    
    try:
        sample_rate = 16000
        recording = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1)
        sd.wait()
        sf.write(save_path, recording, sample_rate)
        return {"status": "recorded", "path": save_path, "duration": duration, "sample_rate": sample_rate}
    except Exception as e:
        return {"error": str(e), "status": "error"}
