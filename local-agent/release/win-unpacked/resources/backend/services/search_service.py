"""
Agent X - 分类搜索服务
支持 finance / law / medical / tax / news_province / news_center / internet
"""
import os
from logger import logger

async def search(
    queries: list[str],
    category: str = "internet",
    time_range: str = "all",
) -> dict:
    """
    分类搜索
    
    Args:
        queries: 搜索查询列表（最多3个）
        category: 搜索类别 - internet/finance/law/medical/tax/news_province/news_center
        time_range: 时间过滤 - all/past_day/past_week/past_month/past_year
    """
    if not queries:
        return {"error": "请提供搜索查询", "results": []}
    
    if len(queries) > 3:
        queries = queries[:3]
    
    # Tavily (primary)
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        try:
            return await _tavily_search(queries, category, time_range, tavily_key)
        except Exception as e:
            logger.warning(f"Tavily search failed: {e}")
    
    # DuckDuckGo fallback
    try:
        return await _duckduckgo_search(queries, category, time_range)
    except Exception as e:
        logger.error(f"DuckDuckGo search failed: {e}")
        return {"error": str(e), "results": []}

async def _tavily_search(queries, category, time_range, api_key):
    import httpx
    
    topic_map = {
        "finance": "finance",
        "law": "general",
        "medical": "general",
        "tax": "general",
        "news_province": "news",
        "news_center": "news",
        "internet": "general",
    }
    
    all_results = []
    async with httpx.AsyncClient(timeout=30) as client:
        for q in queries:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": f"[{category}] {q}",
                    "search_depth": "basic",
                    "max_results": 5,
                    "topic": topic_map.get(category, "general"),
                    "days": _time_range_to_days(time_range),
                    "include_answer": True,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            
            for r in data.get("results", []):
                all_results.append({
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("content", ""),
                    "score": r.get("score", 0),
                    "source": "tavily",
                    "category": category,
                })
            
            if data.get("answer"):
                all_results.insert(0, {
                    "title": "AI Answer",
                    "snippet": data["answer"],
                    "source": "tavily-ai",
                    "category": category,
                    "score": 1.0,
                })
    
    return {"results": all_results, "category": category, "count": len(all_results)}

async def _duckduckgo_search(queries, category, time_range):
    from duckduckgo_search import DDGS
    
    all_results = []
    with DDGS() as ddgs:
        for q in queries:
            try:
                results = ddgs.text(f"[{category}] {q}", max_results=5)
                for r in results:
                    all_results.append({
                        "title": r.get("title", ""),
                        "url": r.get("href", ""),
                        "snippet": r.get("body", ""),
                        "source": "duckduckgo",
                        "category": category,
                    })
            except Exception as e:
                logger.warning(f"DDG search error for '{q}': {e}")
    
    return {"results": all_results, "category": category, "count": len(all_results)}

def _time_range_to_days(time_range: str) -> int:
    map = {
        "all": 0,
        "past_day": 1,
        "past_week": 7,
        "past_month": 30,
        "past_year": 365,
    }
    return map.get(time_range, 0)

# 别名：供 agent_loop 调用
async def classified_search(queries: list[str], category: str = "internet", time_range: str = "all") -> dict:
    """分类搜索（agent_loop 兼容接口）"""
    return await search(queries=queries, category=category, time_range=time_range)
