"""记忆 API 路由"""
from fastapi import APIRouter, HTTPException
from services.memory_service import get_memory_service
from schemas import MemoryUpdateRequest, MemorySearchRequest

router = APIRouter(prefix="/api/memory", tags=["memory"])

@router.get("")
async def memory_status():
    memory = get_memory_service()
    return {
        "dir": str(memory.memory_dir),
        "user_file": str(memory.user_file),
        "files": memory.list_memory_files(),
        "user_profile": memory.get_user_profile(),
    }

@router.get("/user")
async def get_memory_user_profile():
    memory = get_memory_service()
    return {"content": memory.get_user_profile(), "path": str(memory.user_file)}

@router.put("/user")
async def update_memory_user_profile(body: MemoryUpdateRequest):
    memory = get_memory_service()
    path = memory.update_user_profile(body.content)
    return {"status": "ok", "path": path}

@router.post("/search")
async def search_memory(body: MemorySearchRequest):
    if not body.query:
        return {"results": []}
    memory = get_memory_service()
    return {"results": memory.search(body.query, top_k=body.top_k)}

@router.get("/file/{rel_path:path}")
async def read_memory_file(rel_path: str):
    memory = get_memory_service()
    try:
        return memory.read_memory_file(rel_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="记忆文件不存在")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.delete("/file/{rel_path:path}")
async def delete_memory_file(rel_path: str):
    memory = get_memory_service()
    try:
        removed = memory.delete_memory_file(rel_path)
        return {"status": "ok", "removed": removed}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
