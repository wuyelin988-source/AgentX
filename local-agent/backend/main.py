# Fix: 清除灵犀设置的 PYTHONHOME，避免 Python 3.13 加载 3.12 标准库崩溃
if "PYTHONHOME" in __import__('os').environ:
    __import__('os').environ.pop('PYTHONHOME', None)
if "PYTHONPATH" in __import__('os').environ:
    __import__('os').environ.pop('PYTHONPATH', None)

import argparse
import base64
import json
import asyncio
import sys
import os
import time
import platform
from pathlib import Path
from contextlib import asynccontextmanager

sys.path.insert(0, str(Path(__file__).parent))

import uvicorn
import config
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from config import init_dirs, BACKEND_PORT
from routes.chat import router as chat_router
from routes.models import router as models_router
from routes.ws import router as ws_router
from routes.image import router as image_router
from routes.stt import router as stt_router
from routes.node import router as node_router
from routes.search import router as search_router
from routes.system import router as system_router
from routes.pip_route import router as pip_router
from routes.desktop import router as desktop_router
from routes.wps_collab import router as wps_collab_router
from routes.export import router as export_router
from routes.skills import router as skills_router
from services.skill_loader import skill_loader
from services.cron_scheduler import cron_scheduler
from services.mcp_adapter import mcp_adapter, MCPServer
from services.error_handler import ErrorLoggingMiddleware, RequestLoggingMiddleware
# Rate limiting
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.middleware import SlowAPIMiddleware
from slowapi.errors import RateLimitExceeded


@asynccontextmanager
async def lifespan(app: FastAPI):
    from config import AGENT_DIR
    from services.agent_loop import AgentLoop
    from services.llm import llm_router

    # Cron 任务持久化 + AgentLoop 回调
    tasks_file = os.path.join(str(AGENT_DIR), "cron_tasks.json")
    cron_scheduler.load_from_file(tasks_file)

    # 创建 AgentLoop 实例供 cron 回调
    _cron_agent = AgentLoop(
        model_router=llm_router,
        workspace=str(AGENT_DIR),
    )

    async def _cron_execute(prompt: str, job_id: str):
        """Cron 任务触发时调用 AgentLoop"""
        print(f"[Cron] Executing job {job_id}: {prompt[:50]}...")
        log_dir = os.path.join(str(config.AGENT_DIR), "cron_logs")
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, f"{job_id}.json")
        try:
            result = await _cron_agent.run(prompt, mode="craft", task_id=job_id)
            with open(log_path, "w", encoding="utf-8") as f:
                json.dump({
                    "job_id": job_id,
                    "prompt": prompt,
                    "status": "completed",
                    "finished_at": time.time(),
                    "result": result,
                }, f, ensure_ascii=False, indent=2, default=str)
        except Exception as e:
            print(f"[Cron] Job {job_id} execution error: {e}")
            with open(log_path, "w", encoding="utf-8") as f:
                json.dump({
                    "job_id": job_id,
                    "prompt": prompt,
                    "status": "failed",
                    "finished_at": time.time(),
                    "error": str(e),
                }, f, ensure_ascii=False, indent=2, default=str)

    cron_scheduler.set_callback(_cron_execute)
    asyncio.create_task(cron_scheduler.run())

    yield

    # 关闭时
    cron_scheduler.stop()
    await mcp_adapter.shutdown()


app = FastAPI(title="Agent X Backend", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    # 仅允许本地来源：Electron渲染进程和开发服务器
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:18721",
        "http://127.0.0.1:18721",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(models_router)
app.include_router(ws_router)
app.include_router(image_router)
app.include_router(stt_router)
app.include_router(node_router)
app.include_router(search_router)
app.include_router(system_router)
app.include_router(pip_router)
app.include_router(desktop_router)
app.include_router(wps_collab_router)
app.include_router(export_router)
app.include_router(skills_router)




@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    from logger import logger
    import traceback
    logger.error(f"Unhandled: {request.method} {request.url.path}: {exc}")
    logger.error(traceback.format_exc())
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=500,
        content={"ok": False, "error": "Internal server error", "detail": str(exc)},
    )

@app.middleware("http")
async def catch_exceptions_middleware(request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        from logger import logger
        import traceback
        logger.error(f"Middleware caught: {request.method} {request.url.path}: {exc}")
        logger.error(traceback.format_exc())
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=500,
            content={"ok": False, "error": "Internal server error"},
        )

@app.get("/api/health")
@limiter.limit("30/minute")
async def health():
    return {
        "ok": True,
        "service": "agentx-backend",
        "version": app.version,
        "python": sys.version.split()[0],
        "executable": sys.executable,
    }


@app.get("/api/diagnostics")
@limiter.limit("10/minute")
async def diagnostics():
    from services.memory_service import get_memory_service
    from services.browser_runtime import status as browser_status

    memory = get_memory_service()
    skills = skill_loader.list_skills()
    wps = await wps_status()
    checks = {
        "backend": {"ok": True, "port": BACKEND_PORT},
        "python": {
            "ok": True,
            "version": sys.version.split()[0],
            "executable": sys.executable,
            "platform": platform.platform(),
            "backend_dir": str(config.BACKEND_DIR),
        },
        "workspace": {"ok": config.WORKSPACE_DIR.exists(), "path": str(config.WORKSPACE_DIR)},
        "skills": {
            "ok": len(skills) > 0,
            "count": len(skills),
            "builtin": sum(1 for item in skills if item.get("source") == "builtin"),
            "user": sum(1 for item in skills if item.get("source") == "user"),
        },
        "memory": {
            "ok": memory.user_file.exists(),
            "configured": memory.is_profile_configured(),
            "dir": str(memory.memory_dir),
            "files": len(memory.list_memory_files()),
        },
        "cron": {"ok": True, "jobs": len(cron_scheduler.list_jobs())},
        "wps": {"ok": bool(wps.get("ok")), "reason": wps.get("reason"), "message": wps.get("message")},
        "browser": browser_status(),
    }
    required = ["backend", "python", "workspace", "skills", "memory", "cron"]
    overall_ok = all(bool(checks[name].get("ok")) for name in required)
    return {"ok": overall_ok, "checks": checks}


@app.get("/")
async def root():
    return {"service": "agent-x-backend", "status": "running", "version": "0.2.0"}


@app.get("/api/wps/status")
async def wps_status():
    """Check WPS credential and a low-risk cloud API."""
    sid = os.getenv("WPS_SID") or os.getenv("TMP_LX_UUID")
    meta_path = config.AGENT_DIR / "wps_auth.json"
    meta = {}
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception as e:
            from config import log_warn
            log_warn(f"WPS 凭证解析失败: {e}")
            meta = {}
    cookie_count = int(meta.get("cookieCount") or 0)
    if not cookie_count and os.getenv("WPS_COOKIE_JSON"):
        try:
            cookie_count = len(json.loads(base64.b64decode(os.getenv("WPS_COOKIE_JSON", "")).decode("utf-8")))
        except Exception as e:
            from config import log_warn
            log_warn(f"WPS cookie 解析失败: {e}")
            cookie_count = 0
    source = os.getenv("WPS_COOKIE_SOURCE") or meta.get("source") or ("env" if sid else "")
    synced_at = os.getenv("WPS_COOKIE_SYNCED_AT") or meta.get("syncedAt")
    if not sid:
        return {
            "ok": False,
            "credential": False,
            "api_ok": False,
            "reason": "missing_cookie",
            "source": source,
            "synced_at": synced_at,
            "cookie_count": cookie_count,
            "message": "未检测到 WPS 登录凭证，请先登录 WPS/金山文档。",
        }
    try:
        scripts_dir = Path(__file__).resolve().parent / "skills" / "builtin" / "wps_docs" / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        import kdocs  # type: ignore
        result = kdocs.list_latest_items(page_size=3)
        if result.get("success"):
            return {
                "ok": True,
                "credential": True,
                "api_ok": True,
                "reason": "ok",
                "source": source,
                "synced_at": synced_at,
                "cookie_count": cookie_count,
                "expires_at": meta.get("expiresAt"),
                "message": "WPS 云文档连接正常。",
                "sid_length": len(sid),
                "sample": result.get("data"),
            }
        error_message = result.get("error") or result.get("message") or "WPS 业务接口返回失败"
        reason = "api_rejected"
        if any(token in str(error_message).lower() for token in ["login", "登录", "unauth", "401", "403"]):
            reason = "expired_or_invalid_cookie"
        return {
            "ok": False,
            "credential": True,
            "api_ok": False,
            "reason": reason,
            "source": source,
            "synced_at": synced_at,
            "cookie_count": cookie_count,
            "expires_at": meta.get("expiresAt"),
            "message": error_message,
            "sid_length": len(sid),
        }
    except Exception as exc:
        return {
            "ok": False,
            "credential": True,
            "api_ok": False,
            "reason": "probe_error",
            "source": source,
            "synced_at": synced_at,
            "cookie_count": cookie_count,
            "expires_at": meta.get("expiresAt"),
            "message": str(exc),
            "sid_length": len(sid),
        }



def _check_port_available(port: int) -> bool:
    """检查端口是否可用"""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _kill_port_holder(port: int) -> bool:
    """尝试释放被占用的端口"""
    if not (1 <= port <= 65535):
        return False
    import subprocess as _sp
    try:
        if os.name == "nt":
            # 用列表参数，避免 shell=True 的注入风险
            result = _sp.run(
                ["netstat", "-ano"],
                capture_output=True, text=True, timeout=5,
            )
            for line in result.stdout.strip().split("\n"):
                if f":{port}" in line and "LISTENING" in line:
                    parts = line.strip().split()
                    pid = parts[-1] if parts else ""
                    if pid.isdigit():
                        _sp.run(
                            ["taskkill", "/F", "/PID", pid],
                            capture_output=True, timeout=5,
                        )
                        import time
                        time.sleep(0.5)
                        return True
        else:
            result = _sp.run(
                ["lsof", "-ti", f":{port}"],
                capture_output=True, text=True, timeout=5,
            )
            pids = result.stdout.strip().split("\n")
            for pid in pids:
                pid = pid.strip()
                if pid.isdigit():
                    _sp.run(["kill", "-9", pid], capture_output=True, timeout=5)
            if result.returncode == 0:
                return True
    except Exception:
        pass
    return False


# --- 定时任务 API ---

@app.get("/api/cron")
async def list_cron_jobs():
    return {"jobs": cron_scheduler.list_jobs()}


@app.post("/api/cron")
async def create_cron_job(body: dict):
    job_id = body.get("id", f"cron_{int(time.time())}")
    job_type = body.get("type", "cron")
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="定时任务内容不能为空")
    if job_type == "onetime":
        run_at = (body.get("run_at") or "").strip()
        if not run_at:
            raise HTTPException(status_code=400, detail="一次性任务需要提供 run_at 时间")
        job = cron_scheduler.add_onetime(job_id, run_at, prompt)
    else:
        schedule = (body.get("schedule") or "0 * * * *").strip()
        if len(schedule.split()) != 5:
            raise HTTPException(status_code=400, detail="Cron 表达式必须是 5 段：分 时 日 月 周")
        job = cron_scheduler.add_cron(job_id, schedule, prompt)
    return {"status": "ok", "job": {"id": job.job_id}}


@app.delete("/api/cron/{job_id}")
async def delete_cron_job(job_id: str):
    cron_scheduler.remove(job_id)
    return {"status": "ok"}


@app.put("/api/cron/{job_id}")
async def update_cron_job(job_id: str, body: dict):
    job = cron_scheduler.cron_jobs.get(job_id) or cron_scheduler.onetime_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="定时任务不存在")
    if "prompt" in body:
        prompt = (body.get("prompt") or "").strip()
        if not prompt:
            raise HTTPException(status_code=400, detail="定时任务内容不能为空")
        job.prompt = prompt
    if job_id in cron_scheduler.cron_jobs:
        if "schedule" in body:
            schedule = (body.get("schedule") or "").strip()
            if len(schedule.split()) != 5:
                raise HTTPException(status_code=400, detail="Cron 表达式必须是 5 段：分 时 日 月 周")
            job.schedule = schedule
        if "enabled" in body:
            job.enabled = bool(body["enabled"])
    elif "run_at" in body:
        run_at = (body.get("run_at") or "").strip()
        if not run_at:
            raise HTTPException(status_code=400, detail="一次性任务需要提供 run_at 时间")
        job.run_at = run_at
    cron_scheduler.save_to_file()
    return {"status": "ok", "job": {"id": job_id}}


@app.get("/api/cron/{job_id}/logs")
async def get_cron_logs(job_id: str):
    log_path = config.AGENT_DIR / "cron_logs" / f"{job_id}.json"
    if not log_path.exists():
        return {"job_id": job_id, "logs": None, "message": "暂无执行日志"}
    try:
        return {"job_id": job_id, "logs": json.loads(log_path.read_text(encoding="utf-8"))}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"读取日志失败：{exc}")


# --- 知识库 RAG API ---

@app.get("/api/memory")
async def memory_status():
    from services.memory_service import get_memory_service
    memory = get_memory_service()
    return {
        "dir": str(memory.memory_dir),
        "user_file": str(memory.user_file),
        "files": memory.list_memory_files(),
        "user_profile": memory.get_user_profile(),
    }


@app.get("/api/memory/user")
async def get_memory_user_profile():
    from services.memory_service import get_memory_service
    memory = get_memory_service()
    return {"content": memory.get_user_profile(), "path": str(memory.user_file)}


@app.put("/api/memory/user")
async def update_memory_user_profile(body: dict):
    from services.memory_service import get_memory_service
    content = body.get("content", "")
    if not isinstance(content, str) or not content.strip():
        raise HTTPException(status_code=400, detail="USER.md 内容不能为空")
    memory = get_memory_service()
    path = memory.update_user_profile(content)
    return {"status": "ok", "path": path}


@app.post("/api/memory/search")
async def search_memory(body: dict):
    from services.memory_service import get_memory_service
    query = body.get("query", "")
    top_k = int(body.get("top_k", 5))
    if not query:
        return {"results": []}
    memory = get_memory_service()
    return {"results": memory.search(query, top_k=top_k)}


@app.get("/api/memory/file/{rel_path:path}")
async def read_memory_file(rel_path: str):
    from services.memory_service import get_memory_service
    memory = get_memory_service()
    try:
        return memory.read_memory_file(rel_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="记忆文件不存在")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/memory/file/{rel_path:path}")
async def delete_memory_file(rel_path: str):
    from services.memory_service import get_memory_service
    memory = get_memory_service()
    try:
        removed = memory.delete_memory_file(rel_path)
        return {"status": "ok", "removed": removed}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/knowledge")
async def list_knowledge():
    from services.knowledge_base import get_knowledge_base
    from config import AGENT_DIR
    kb = get_knowledge_base(str(AGENT_DIR))
    return {"documents": kb.list_documents()}


@app.post("/api/knowledge")
async def add_knowledge_doc(body: dict):
    from services.knowledge_base import get_knowledge_base
    from config import AGENT_DIR
    kb = get_knowledge_base(str(AGENT_DIR))
    file_path = body.get("file_path", "")
    content = body.get("content", "")
    metadata = body.get("metadata", {})
    if not file_path or not content:
        raise HTTPException(status_code=400, detail="file_path and content required")
    count = kb.add_document(file_path, content, metadata)
    return {"status": "ok", "chunks_indexed": count}


@app.delete("/api/knowledge/{file_path:path}")
async def remove_knowledge_doc(file_path: str):
    from services.knowledge_base import get_knowledge_base
    from config import AGENT_DIR
    kb = get_knowledge_base(str(AGENT_DIR))
    kb.remove_document(file_path)
    return {"status": "ok"}


@app.delete("/api/knowledge/conversation/{conv_id}")
async def clear_conversation_memory(conv_id: str):
    """清除指定对话的所有记忆"""
    from services.knowledge_base import get_knowledge_base
    from config import AGENT_DIR
    kb = get_knowledge_base(str(AGENT_DIR))
    removed = kb.remove_by_conversation(conv_id)
    return {"status": "ok", "removed": removed}


@app.post("/api/knowledge/search")
async def search_knowledge(body: dict):
    from services.knowledge_base import get_knowledge_base
    from config import AGENT_DIR
    kb = get_knowledge_base(str(AGENT_DIR))
    query = body.get("query", "")
    top_k = body.get("top_k", 5)
    results = kb.search(query, top_k=top_k)
    return {"results": results}


# --- 工作区文件读取（浏览器模式预览） ---

@app.get("/api/workspace/read")
async def workspace_read(path: str):
    """读取工作区文件内容，供浏览器模式下 PreviewArea 使用"""
    import config as _cfg
    from pathlib import Path as _Path
    file_path = _Path(path)
    # 安全检查：必须在工作区内
    try:
        file_path = file_path.resolve()
        workspace = _Path(str(_cfg.WORKSPACE_DIR)).resolve()
        if not str(file_path).startswith(str(workspace)):
            raise HTTPException(status_code=403, detail="文件路径不在工作区内")
    except Exception:
        raise HTTPException(status_code=400, detail="无效的文件路径")
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    try:
        content = file_path.read_text(encoding="utf-8", errors="replace")
        return {"content": content, "path": str(file_path), "size": file_path.stat().st_size}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取失败: {e}")


# --- MCP 协议 API ---

@app.get("/api/mcp/servers")
async def list_mcp_servers():
    return {"servers": mcp_adapter.list_servers()}


@app.get("/api/mcp/tools")
async def list_mcp_tools():
    return {"tools": mcp_adapter.get_tools_for_agent()}


@app.post("/api/mcp/servers")
async def register_mcp_server(body: dict):
    server = MCPServer(
        name=body.get("name", ""),
        command=body.get("command", ""),
        args=body.get("args", []),
        env=body.get("env", {}),
        enabled=body.get("enabled", True),
    )
    mcp_adapter.register_server(server)
    return {"status": "ok"}


@app.delete("/api/mcp/servers/{name}")
async def unregister_mcp_server(name: str):
    mcp_adapter.unregister_server(name)
    return {"status": "ok"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=BACKEND_PORT)
    parser.add_argument("--agent-dir", type=str, default=None)
    args = parser.parse_args()

    init_dirs(args.agent_dir)

    # 端口冲突处理
    if not _check_port_available(args.port):
        print(f"[Agent X] Port {args.port} is in use, attempting to free...")
        if _kill_port_holder(args.port):
            print(f"[Agent X] Port {args.port} freed successfully")
        else:
            print(f"[Agent X] WARNING: Port {args.port} still in use. Trying to start anyway...")
            print(f"[Agent X] If startup fails, kill the process using port {args.port} manually")

    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=args.port,
        reload=False,
        log_level="info",
        timeout_keep_alive=60,      # 空闲连接 60s 超时
        limit_concurrency=20,       # 最多 20 个并发连接
        limit_max_requests=1000,    # 每个 worker 处理 1000 次后重启（防内存泄漏）
        timeout_graceful_shutdown=10,  # 优雅关闭 10s
    )
