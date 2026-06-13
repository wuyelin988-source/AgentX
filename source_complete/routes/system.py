"""系统监控 + 环境检测路由"""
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

@router.get("/setup/check")
async def check_setup():
    """检测开发环境是否就绪（Ollama / Python / Node.js）"""
    import shutil
    result = {"python": {"version": __import__('sys').version.split()[0], "ok": True}}

    # Node.js
    node_path = shutil.which("node") or shutil.which("node.exe")
    result["nodejs"] = {"installed": bool(node_path), "path": node_path}

    # Ollama
    from services.tools import _detect_ollama
    ollama = _detect_ollama()
    result["ollama"] = ollama

    # Ready check: if ollama running with models, no further setup needed
    result["ready"] = bool(
        ollama.get("running") and ollama.get("models")
    )
    if not result["ready"]:
        if ollama.get("installed") and not ollama.get("running"):
            result["next_step"] = "start_ollama"
        elif ollama.get("installed") and ollama.get("running") and not ollama.get("models"):
            result["next_step"] = "pull_model"
            result["suggested_model"] = "qwen2.5:3b"
        else:
            result["next_step"] = "install_ollama"
            result["ollama_url"] = "https://ollama.com"

    return result

