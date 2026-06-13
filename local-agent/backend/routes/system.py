"""系统监控路由"""
from fastapi import APIRouter
from logger import logger

router = APIRouter(prefix="/api/system", tags=["system"])

@router.get("/info")
async def system_info():
    from services.system_monitor import get_system_info
    return get_system_info()

@router.get("/processes")
async def top_processes(n: int = 10):
    from services.system_monitor import get_top_processes
    return {"processes": get_top_processes(n)}

@router.get("/process/{pid}")
async def process_detail(pid: int):
    from services.system_monitor import get_process_detail
    return get_process_detail(pid)
