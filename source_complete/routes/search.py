"""分类搜索路由"""
from fastapi import APIRouter
from logger import logger
from schemas import SearchRequest

router = APIRouter(prefix="/api/search", tags=["search"])

@router.post("")
async def search(body: SearchRequest):
    from services.search_service import search
    result = await search(
        queries=body.queries,
        category=body.category.value if hasattr(body.category, 'value') else str(body.category),
        time_range=body.time_range.value if hasattr(body.time_range, 'value') else str(body.time_range),
    )
    return result
