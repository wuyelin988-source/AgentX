"""
Agent X Backend - 独立启动脚本
端口: 18721（避免与其他服务冲突）
"""

# Fix: 灵犀(WPS Lingxi)会设置 PYTHONHOME 指向其 Python 3.12 环境,
# 导致 Python 3.13 因 SRE MAGIC 不匹配而崩溃。
# 必须在 import 任何标准库之前清除。
import os
if os.environ.get("PYTHONHOME"):
    os.environ.pop("PYTHONHOME", None)
os.environ.pop("PYTHONPATH", None)

import sys

sys.path.insert(0, r"E:\lingxifuz\local-agent\backend")
os.chdir(r"E:\lingxifuz\local-agent\backend")

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from services.skill_loader import skill_loader
from services.task_manager import task_manager
from routes.chat import router as chat_router
from routes.models import router as models_router

app = FastAPI(title="Agent X Backend", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(chat_router)
app.include_router(models_router)

# WebSocket 端点 — 任务步骤实时推送（注册在根路径避免与 chat router prefix 冲突）
@app.websocket("/ws/{task_id}")
async def task_ws(ws: WebSocket, task_id: str):
    await task_manager.connect(task_id, ws)
    try:
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_text("pong")
    except Exception:
        pass
    finally:
        task_manager.disconnect(task_id, ws)

# 内置工具列表（与 agent_loop.py 保持同步）
BUILTIN_TOOLS = [
    {"name": "python_exec", "description": "在 Python 子进程中执行代码，适合数据处理、文件操作、可视化等", "source": "builtin"},
    {"name": "read_file", "description": "读取文件内容，支持 txt/py/md/json/csv 等文本文件", "source": "builtin"},
    {"name": "write_file", "description": "将内容写入文件，支持覆盖或追加模式", "source": "builtin"},
    {"name": "list_files", "description": "递归列出目录下的文件列表", "source": "builtin"},
    {"name": "search_web", "description": "通过 DuckDuckGo 搜索网络信息", "source": "builtin"},
]


@app.get("/")
async def root():
    return {"service": "agent-x-backend", "status": "running", "version": "0.3.0"}


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "0.3.0"}


@app.get("/api/skills")
async def list_skills():
    file_skills = skill_loader.list_skills()
    return {"skills": file_skills, "builtin_tools": BUILTIN_TOOLS}


@app.get("/api/skills/{name}")
async def get_skill(name: str):
    skill = skill_loader.load_skill(name)
    if not skill:
        raise HTTPException(status_code=404, detail="技能不存在")
    return skill


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=18721, log_level="info")
