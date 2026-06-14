"""图片生成与分析路由"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from logger import logger

router = APIRouter(prefix="/api/image", tags=["image"])

class GenerateRequest(BaseModel):
    prompt: str
    model: str = "dall-e-3"
    size: str = "1024x1024"
    quality: str = "standard"

class AnalyzeRequest(BaseModel):
    image_path: Optional[str] = None
    image_base64: Optional[str] = None
    prompt: str = "请描述这张图片的内容。"
    model: Optional[str] = None

@router.post("/generate")
async def generate(body: GenerateRequest):
    from services.image_service import generate_image
    result = await generate_image(
        prompt=body.prompt,
        model=body.model,
        size=body.size,
        quality=body.quality,
    )
    return result

@router.post("/analyze")
async def analyze(body: AnalyzeRequest):
    from services.image_service import analyze_image
    result = await analyze_image(
        image_path=body.image_path,
        image_base64=body.image_base64,
        prompt=body.prompt,
        model=body.model,
    )
    return result
