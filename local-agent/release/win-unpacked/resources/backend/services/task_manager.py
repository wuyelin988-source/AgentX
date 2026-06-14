import json
from typing import Any
from fastapi import WebSocket

_connections: dict[str, list[WebSocket]] = {}


class TaskManager:
    async def connect(self, task_id: str, ws: WebSocket):
        await ws.accept()
        if task_id not in _connections:
            _connections[task_id] = []
        _connections[task_id].append(ws)

    def disconnect(self, task_id: str, ws: WebSocket):
        if task_id in _connections:
            _connections[task_id] = [c for c in _connections[task_id] if c != ws]
            if not _connections[task_id]:
                del _connections[task_id]

    async def emit_step(self, task_id: str, step: dict):
        msg = {"type": "step_update", "data": {**step, "taskId": task_id}}
        await self._broadcast(task_id, msg)

    async def emit_complete(self, task_id: str, artifacts: list):
        msg = {
            "type": "task_complete",
            "data": {"taskId": task_id, "allArtifacts": artifacts},
        }
        await self._broadcast(task_id, msg)

    async def emit_error(self, task_id: str, step_id: str, message: str):
        msg = {"type": "error", "data": {"stepId": step_id, "message": message}}
        await self._broadcast(task_id, msg)

    async def _broadcast(self, task_id: str, msg: dict):
        if task_id not in _connections:
            return
        dead = []
        for ws in _connections[task_id]:
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(task_id, ws)


task_manager = TaskManager()
