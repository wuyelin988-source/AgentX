from fastapi import APIRouter
from pydantic import BaseModel
from typing import Any

from services.desktop_automation import execute_action
from logger import logger

router = APIRouter(prefix="/api/desktop", tags=["desktop"])


class DesktopActionRequest(BaseModel):
    action: str
    params: dict[str, Any] = {}


@router.post("/action")
async def desktop_action(body: DesktopActionRequest):
    """执行桌面操作：鼠标、键盘、窗口、截图、OCR、语音、进程"""
    logger.info(f"Desktop action: {body.action}")
    result = await execute_action(body.action, body.params)
    return result


@router.get("/screen")
async def get_screen():
    """获取屏幕信息"""
    from services.desktop_automation import get_screen_info
    return get_screen_info()


@router.get("/windows")
async def list_windows():
    """列出所有窗口"""
    from services.desktop_automation import window_list
    return {"windows": window_list()}


@router.get("/processes")
async def list_processes(filter: str | None = None):
    """列出进程"""
    from services.desktop_automation import process_list
    return {"processes": process_list(filter)}
