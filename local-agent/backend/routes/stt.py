"""语音转文字路由"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import Optional
from logger import logger

router = APIRouter(prefix="/api/stt", tags=["stt"])

@router.post("/transcribe")
async def transcribe(file: UploadFile = File(...), language: str = Form("zh")):
    import tempfile, os
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    content = await file.read()
    tmp.write(content)
    tmp.close()
    
    try:
        from services.stt_service import speech_to_text
        result = await speech_to_text(tmp.name, language=language)
        return result
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass

@router.post("/record")
async def record(duration: float = 5.0):
    from services.stt_service import record_audio, speech_to_text
    rec = await record_audio(duration=duration)
    if rec.get("status") != "recorded":
        return rec
    result = await speech_to_text(rec["path"])
    return result
