"""图片生成与分析路由"""
from fastapi import APIRouter, HTTPException
from logger import logger
from schemas import GenerateImageRequest, AnalyzeImageRequest

router = APIRouter(prefix="/api/image", tags=["image"])

@router.post("/generate")
async def generate(body: GenerateImageRequest):
    from services.image_service import generate_image
    result = await generate_image(
        prompt=body.prompt,
        model=body.model,
        size=body.size,
        quality=body.quality,
    )
    return result

@router.post("/analyze")
async def analyze(body: AnalyzeImageRequest):
    from services.image_service import analyze_image
    result = await analyze_image(
        image_path=body.image_path,
        image_base64=body.image_base64,
        prompt=body.prompt,
        model=body.model,
    )
    return result
