"""分类搜索路由"""
from fastapi import APIRouter
from pydantic import BaseModel
from logger import logger

router = APIRouter(prefix="/api/search", tags=["search"])

class SearchRequest(BaseModel):
    queries: list[str]
    category: str = "internet"
    time_range: str = "all"

@router.post("")
async def search(body: SearchRequest):
    from services.search_service import search
    result = await search(
        queries=body.queries,
        category=body.category,
        time_range=body.time_range,
    )
    return result
