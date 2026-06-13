from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from services.task_manager import task_manager

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    await task_manager.connect(task_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        task_manager.disconnect(task_id, websocket)
