"""
Agent X - Unified Tool Functions
独立工具函数，供 skill_executor 和 cron 共同引用。
# 从旧工具模块合并而来，消除交叉依赖
"""

import ast
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from typing import Any, Optional

import config as _cfg
from services.llm import llm_router
from services.sandbox import execute_code
from services.task_manager import task_manager
from services.skill_loader import skill_loader


# ============================================================
# Python 代码执行
# ============================================================

async def _python_exec(code: str, work_dir: str = ".", task_id: str = "") -> dict:
    """Execute Python code in sandbox."""
    result = await execute_code(code=code, work_dir=work_dir, task_id=task_id)
    if isinstance(result, dict) and "output" in result:
        return result
    if isinstance(result, str):
        return {"output": result, "returncode": 0, "artifacts": []}
    return {"output": str(result), "returncode": 0, "artifacts": []}


def _python_exec_fallback(code: str, timeout: int = 60) -> dict:
    """Fallback: execute Python code via subprocess directly."""
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "output": proc.stdout.strip() or proc.stderr.strip() or "(no output)",
            "returncode": proc.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"output": "[Timeout]", "returncode": -1}
    except Exception as e:
        return {"output": str(e), "returncode": -1}


async def _powershell_exec(command: str) -> dict:
    """Execute PowerShell command (sandboxed via regex filter)."""
    if not command.strip():
        return {"error": "PowerShell 命令为空", "output": "", "returncode": -1}
    # Security filter: block destructive commands
    _dangerous_keywords = [
        "Remove-Item", "rm ", "rd ", "del ", "rmdir",
        "Format-Volume", "Clear-Content", "Clear-Item",
        "Disable-", "Stop-Computer", "Restart-Computer",
        "Set-ExecutionPolicy", "Add-LocalGroupMember",
        "reg delete", "reg add", "sc delete",
        "net user", "net localgroup", "net stop",
        "wmic", "cscript", "mshta",
    ]
    _cmd_lower = command.lower()
    for kw in _dangerous_keywords:
        if kw.lower() in _cmd_lower:
            return {"error": f"PowerShell 命令被安全策略拦截: 高危关键词 '{kw}'", "output": "", "returncode": -1}
    shell_exe = (
        shutil.which("powershell.exe")
        or shutil.which("powershell")
        or shutil.which("pwsh.exe")
        or shutil.which("pwsh")
    )
    if not shell_exe:
        return {"error": "未找到 PowerShell", "output": "", "returncode": -1}
    try:
        proc = await asyncio.create_subprocess_exec(
            shell_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=45)
        out = stdout.decode("utf-8", errors="replace").strip()
        err = stderr.decode("utf-8", errors="replace").strip()
        if err:
            out = f"{out}\n[stderr]\n{err}".strip()
        return {"output": out or "(无输出)", "returncode": proc.returncode}
    except asyncio.TimeoutError:
        return {"output": "[Timeout]", "returncode": -1}
    except Exception as e:
        return {"output": str(e), "returncode": -1}


# ============================================================
# 文件操作
# ============================================================

def _resolve_safe_path(path: str, workspace: str) -> str:
    """Resolve and validate path is within workspace bounds."""
    if not path or path.strip() in (".", ""):
        return workspace
    resolved = os.path.abspath(os.path.join(workspace, path))
    workspace_abs = os.path.abspath(workspace)
    if not resolved.startswith(workspace_abs):
        return workspace_abs
    return resolved


def _is_blocked_read_path(path: str) -> bool:
    """Check if file read should be blocked for security."""
    blocked_paths = [
        os.path.expandvars("%USERPROFILE%\\AppData\\Local"),
        os.path.expandvars("%USERPROFILE%\\AppData\\Roaming"),
        os.path.expandvars("%APPDATA%"),
        os.path.expandvars("%LOCALAPPDATA%"),
        "C:\\Windows\\System32\\config",
        "C:\\Windows\\System32\\drivers\\etc",
        "C:\\Windows\\Microsoft.NET",
        "C:\\ProgramData\\Microsoft",
    ]
    abs_path = os.path.abspath(path)
    for blocked in blocked_paths:
        if abs_path.startswith(blocked):
            return True
    return False


def _read_file(path: str, encoding: str = "utf-8") -> dict:
    """Read file content with size limit."""
    if _is_blocked_read_path(path):
        return {"error": "读取被安全策略阻止", "path": path}
    if not os.path.isfile(path):
        return {"error": f"文件不存在: {path}", "path": path}
    try:
        size = os.path.getsize(path)
        limit = 100 * 1024 * 1024
        if size > limit:
            return {"error": f"文件过大 ({size / 1024 / 1024:.1f}MB)，限制 {limit / 1024 / 1024}MB", "path": path}
        with open(path, "r", encoding=encoding, errors="replace") as f:
            content = f.read()
        return {"content": content, "path": path, "size": size}
    except UnicodeDecodeError:
        try:
            with open(path, "r", encoding="gbk", errors="replace") as f:
                content = f.read()
            return {"content": content, "path": path, "size": size, "encoding": "gbk"}
        except Exception as e:
            return {"error": f"解码失败: {e}", "path": path}
    except Exception as e:
        return {"error": str(e), "path": path}


def _write_file(path: str, content: str, mode: str = "write") -> dict:
    """Write content to file."""
    try:
        dirname = os.path.dirname(path)
        if dirname:
            os.makedirs(dirname, exist_ok=True)
        flag = "w" if mode == "write" else "a"
        with open(path, flag, encoding="utf-8") as f:
            f.write(content)
        return {"path": path, "size": len(content.encode("utf-8")), "mode": mode}
    except Exception as e:
        return {"error": str(e), "path": path}


def _list_files(root: str, ext: str = "", max_results: int = 100) -> dict:
    """List files in directory with optional extension filter."""
    if not os.path.isdir(root):
        root = _cfg.WORKSPACE_DIR
    results = []
    try:
        for entry in sorted(os.listdir(root))[:max_results]:
            fpath = os.path.join(root, entry)
            is_dir = os.path.isdir(fpath)
            if ext and not entry.endswith(ext):
                continue
            try:
                size = os.path.getsize(fpath) if not is_dir else 0
            except Exception:
                size = 0
            results.append({
                "name": entry,
                "type": "dir" if is_dir else "file",
                "size": size,
                "path": fpath,
            })
        return {"files": results, "root": root, "count": len(results)}
    except Exception as e:
        return {"error": str(e), "root": root, "files": []}


# ============================================================
# 搜索
# ============================================================

async def _search_web(query: str, max_results: int = 50) -> dict:
    """Web search via Tavily (primary) + DDG (fallback), threaded."""
    import asyncio as _aio

    def _sync_tavily() -> dict:
        try:
            import httpx
            api_key = os.environ.get("TAVILY_API_KEY", "")
            if not api_key:
                return {"query": query, "count": 0, "results": [], "error": "no_tavily_key"}
            client = httpx.Client(timeout=12)
            resp = client.post(
                "https://api.tavily.com/search",
                json={"query": query, "max_results": min(max_results, 10), "include_answer": False},
                headers={"Authorization": f"Bearer {api_key}"},
            )
            resp.raise_for_status()
            data = resp.json()
            results = []
            for item in data.get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("content", ""),
                })
            return {"query": query, "count": len(results), "results": results, "source": "Tavily"}
        except Exception as e:
            return {"query": query, "count": 0, "results": [], "error": f"tavily_failed: {e}"}

    def _sync_ddg() -> dict:
        try:
            from duckduckgo_search import DDGS
            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    results.append({
                        "title": r.get("title", ""),
                        "url": r.get("href", ""),
                        "snippet": r.get("body", ""),
                    })
            return {"query": query, "count": len(results), "results": results[:max_results], "source": "DuckDuckGo"}
        except Exception as e:
            return {"query": query, "count": 0, "results": [], "error": f"ddg_failed: {e}"}

    # 先尝试Tavily, 失败再尝试DDG
    tavily_result = await _aio.wait_for(_aio.to_thread(_sync_tavily), timeout=15)
    if tavily_result.get("results"):
        return tavily_result

    ddg_result = await _aio.wait_for(_aio.to_thread(_sync_ddg), timeout=15)
    if ddg_result.get("results"):
        return ddg_result

    return {"query": query, "count": 0, "results": [], "error": f"所有搜索均失败: tavily={tavily_result.get('error','')}, ddg={ddg_result.get('error','')}", "source": "none"}


# ============================================================
# 记忆
# ============================================================

def _get_memory(query: str) -> dict:
    """Retrieve memory context."""
    try:
        from services.memory_service import get_memory_service
        memory = get_memory_service()
        context = memory.build_context(query, top_k=3)
        return {"context": context, "query": query}
    except Exception as e:
        return {"error": str(e), "context": ""}


def _write_memory(content: str, category: str = "note") -> dict:
    """Write to memory."""
    try:
        from services.memory_service import get_memory_service
        memory = get_memory_service()
        memory.save_to_memory(content, category)
        return {"success": True, "category": category}
    except Exception as e:
        return {"error": str(e)}


# ============================================================
# 图像 / 语音
# ============================================================

def _generate_image(prompt: str, size: str = "1024x1024") -> dict:
    """Generate image via API."""
    try:
        from services.image_service import generate_image as _gi
        result = _gi(prompt, size=size)
        return result
    except Exception as e:
        return {"error": str(e)}


def _speech_to_text(file_path: str) -> dict:
    """Speech to text via API."""
    try:
        from services.stt_service import transcribe
        result = transcribe(file_path)
        return result
    except Exception as e:
        return {"error": str(e)}


def _text_to_speech(text: str, output_path: str = "") -> dict:
    """Text to speech via API."""
    try:
        from services.voice_service import text_to_speech as _tts
        result = _tts(text, output_path=output_path)
        return result
    except Exception as e:
        return {"error": str(e)}


# ============================================================
# 正则 / 辅助函数（从 skill_executor._shared 迁移）
# ============================================================

_RE_CODE_BLOCK = re.compile(r"```(?:python|json)", re.I)
_RE_TOOL_MARKER = re.compile(r'"tool"\s*:|<\|DSML\|>|<tool_calls>', re.I)
_RE_TOOL_MARKER_ALT = re.compile(r"'tool'\s*:")
_RE_CLEAN_CODE_BLOCK = re.compile(r"```(?:python|json|javascript)\s*.*?```", re.DOTALL | re.I)
_RE_CLEAN_DSML = re.compile(r"<\|DSML\|>.*?(?:</tool_calls>|$)", re.DOTALL | re.I)
_RE_CLEAN_TOOL_JSON_DQ = re.compile(r"\{[^{}]*\"tool\"\s*:\s*\"[^\"]+\"[^{}]*\}", re.DOTALL)
_RE_CLEAN_TOOL_JSON_SQ = re.compile(r"\{[^{}]*'tool'\s*:\s*'[^']+'[^{}]*\}", re.DOTALL)
_RE_SKILL_BRACKET = re.compile(r"^\s*\[([^\]]+)\]\s*(.*)$", re.DOTALL)
_RE_SKILL_SLASH = re.compile(r"^\s*/([a-zA-Z0-9_-]+)\b\s*(.*)$", re.DOTALL)
_RE_JSON_FROM_LLM = re.compile(r'```json\s*(\{[^`]+\})\s*```', re.DOTALL)
_RE_NO_MODULE = re.compile(r"(?:No module named|import)\s*['\"]?(\w+)", re.I)


def _split_llm_for_chat(text: str) -> tuple[str, bool]:
    """Separate chat text from executable blocks (code/tool JSON)."""
    has_exec = bool(
        _RE_CODE_BLOCK.search(text)
        or _RE_TOOL_MARKER.search(text)
        or _RE_TOOL_MARKER_ALT.search(text)
    )
    chat = _RE_CLEAN_CODE_BLOCK.sub("", text)
    chat = _RE_CLEAN_DSML.sub("", chat)
    chat = _RE_CLEAN_TOOL_JSON_DQ.sub("", chat)
    chat = _RE_CLEAN_TOOL_JSON_SQ.sub("", chat)
    chat = "\n".join(
        line for line in chat.splitlines()
        if not re.search(r"\b(the user|let me|this is a|i need to|i should|asking me)\b", line, re.I)
    )
    return chat.strip(), has_exec


def _is_tool_failure(result: str) -> bool:
    if not result:
        return False
    markers = ("Traceback", "[stderr]", "exit=-", "exit=1", "exit=2",
               "工具执行失败", "安全策略", "[异常]", "[超时]")
    return any(m in result for m in markers)


def _failure_signature(result: str) -> str:
    import hashlib
    for line in result.splitlines():
        if any(k in line for k in ("Error", "Exception", "exit=", "失败", "Traceback")):
            return hashlib.md5(line.strip().encode()).hexdigest()[:12]
    return hashlib.md5(result[:120].encode()).hexdigest()[:12]


def _failure_strategy_hint(result: str) -> str:
    lower = result.lower()
    if "importerror" in lower or "modulenotfound" in lower:
        return "缺少依赖包。请用 pip_install 安装缺失的库，然后重试。"
    if "filenotfound" in lower or "no such file" in lower:
        return "文件不存在。请用 list_files 确认路径，或让用户提供正确路径。"
    if "timeout" in lower or "timed out" in lower:
        return "执行超时。请简化代码或拆分任务，减少单次处理量。"
    if "permission" in lower or "access denied" in lower or "denied" in lower:
        return "权限不足。请改用低权限操作，或让用户以管理员身份运行。"
    if "connection" in lower or "refused" in lower or "network" in lower:
        return "网络连接失败。请检查 URL 是否正确，或改用 browser_navigate 访问。"
    if "syntax" in lower or "indentation" in lower:
        return "代码语法错误。请修正语法后重试。"
    if "keyerror" in lower or "attributeerror" in lower:
        return "数据字段不存在。请先检查数据结构（print/summary），再处理。"
    if "memory" in lower or "out of memory" in lower:
        return "内存不足。请减少数据量（分页/采样），或使用更高效的算法。"
    if "安全策略" in result or "已拒绝执行" in result:
        return "操作被安全策略拦截。请改用更安全的替代方案。"
    return "上次策略失败。请换一种方法：更换工具、更换参数、或拆分为更小的步骤。"


def _collect_artifacts_fast(work_dir: str) -> list[dict]:
    """Collect artifact files from work directory."""
    artifacts = []
    try:
        for fname in sorted(os.listdir(work_dir)):
            fpath = os.path.join(work_dir, fname)
            if os.path.isfile(fpath) and not fname.startswith(".") and not fname.endswith(".py"):
                ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else "unknown"
                size = os.path.getsize(fpath)
                artifacts.append({
                    "name": fname, "path": fpath, "type": ext,
                    "size": f"{size/1024:.1f}KB" if size > 1024 else f"{size}B",
                    "size_bytes": size,
                })
    except Exception as e:
        from config import log_warn
        log_warn(f"产物收集失败: {e}")
    return artifacts

def _detect_ollama() -> dict:
    """Detect Ollama installation and available models (quick probe)."""
    import subprocess as _sp
    result = {"installed": False, "running": False, "models": []}
    try:
        check = _sp.run(["ollama", "--version"], capture_output=True, text=True, timeout=5)
        if check.returncode == 0:
            result["installed"] = True
    except (FileNotFoundError, OSError):
        return result
    except Exception:
        return result

    try:
        import urllib.request as _ur
        req = _ur.Request("http://localhost:11434/api/tags")
        with _ur.urlopen(req, timeout=3) as resp:
            data = __import__('json').loads(resp.read())
            result["running"] = True
            result["models"] = [m.get("name", "") for m in data.get("models", [])]
    except Exception:
        pass
    return result



