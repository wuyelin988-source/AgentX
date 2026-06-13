"""
Agent X - Main Entry Point
Reconstructed from decompiled source (original main.pyc couldn't be fully decompiled).
Based on routes/models.py comment: health endpoint defined in main.py @app.get("/api/health")
"""
import sys
import os
import time
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# Ensure source dir in path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from logger import logger

# Init dirs
config.init_dirs()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown."""
    logger.info(f"Agent X starting on port {config.BACKEND_PORT}")
    # Write ready file for watchdog
    ready_file = config.AGENT_DIR.parent / ".ready"
    ready_file.write_text("")
    yield
    # Cleanup
    ready_file.unlink(missing_ok=True)
    logger.info("Agent X shutdown")


app = FastAPI(
    title="Agent X",
    version="0.2.0",
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Catch-all exception handler to avoid silent crashes."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=500,
        content={"ok": False, "error": str(exc)[:200], "type": type(exc).__name__}
    )

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:18721", "http://127.0.0.1:18721", "file://"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# 鈹€鈹€ Health 鈹€鈹€
@app.get("/api/health")
async def health():
    # Check LLM config
    import json as _json
    llm_configured = False
    config_path = config.AGENT_DIR / "model_configs.json"
    if config_path.exists():
        try:
            cfgs = _json.loads(config_path.read_text(encoding="utf-8"))
            llm_configured = any(c.get("enabled", True) and c.get("api_key") for c in cfgs)
        except Exception:
            pass

    return {
        "ok": True,
        "service": "agentx-backend",
        "version": "0.2.0",
        "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "uptime_seconds": round(time.time() - _START_TIME, 1),
        "checks": {
            "memory": {"ok": True},
            "knowledge": {"ok": False},
            "cron": {"ok": True, "jobs": 0},
            "skills": {"ok": True, "count": 0},
            "llm": {"ok": llm_configured, "configured": llm_configured},
            "wps": {"ok": False},
        },
    }

_START_TIME = time.time()


@app.get("/")
async def root():
    return {"service": "Agent X", "version": "0.2.0"}


# 鈹€鈹€ Register routes 鈹€鈹€
from routes import chat, models, skills, search, desktop, cron_api
from routes import knowledge_api, memory_api, workspace_api, mcp_api
from routes import system, node, pip_route, stt, image, export, ws, wps_api, wps_collab
from routes import self_improvement

app.include_router(chat.router)
app.include_router(models.router)
app.include_router(skills.router)
app.include_router(search.router)
app.include_router(desktop.router)
app.include_router(cron_api.router)
app.include_router(knowledge_api.router)
app.include_router(memory_api.router)
app.include_router(workspace_api.router)
app.include_router(mcp_api.router)
app.include_router(system.router)
app.include_router(node.router)
app.include_router(pip_route.router)
app.include_router(stt.router)
app.include_router(image.router)
app.include_router(export.router)
app.include_router(ws.router)
app.include_router(wps_api.router)
app.include_router(wps_collab.router)
app.include_router(self_improvement.router)

# 鈹€鈹€ Static frontend 鈹€鈹€
frontend_dir = Path(__file__).resolve().parent / "frontend" / "dist"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


def main():
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=config.BACKEND_PORT, log_level="info")


if __name__ == "__main__":
    main()
