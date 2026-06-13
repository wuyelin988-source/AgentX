"""
Agent X browser runtime.

Starts or reuses a local Chromium/Chrome instance with a remote debugging
endpoint so the browser skill can connect through nodriver.
"""
from __future__ import annotations

import asyncio
import os
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen


_proc: subprocess.Popen | None = None
_endpoint: str = ""


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _candidate_browsers() -> list[str]:
    env_path = os.getenv("AGENTX_CHROME_PATH") or os.getenv("MUSA_BROWSER_EXECUTABLE_PATH")
    candidates = [env_path] if env_path else []
    local = os.getenv("LOCALAPPDATA", "")
    program_files = os.getenv("PROGRAMFILES", r"C:\Program Files")
    program_files_x86 = os.getenv("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
    candidates.extend([
        str(Path(program_files) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        str(Path(program_files_x86) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        str(Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        str(Path(program_files) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
        str(Path(program_files_x86) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
    ])
    return [c for c in candidates if c and Path(c).is_file()]


def _wait_for_endpoint(endpoint: str, timeout: float = 8.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(endpoint.rstrip("/") + "/json/version", timeout=1.5) as resp:
                return resp.status == 200
        except Exception:
            time.sleep(0.2)
    return False


def get_cdp_endpoint(headed: bool = False) -> str:
    """Return an HTTP CDP endpoint, starting Chrome if needed."""
    global _proc, _endpoint
    if _endpoint and _wait_for_endpoint(_endpoint, timeout=0.5):
        return _endpoint

    browser = _candidate_browsers()
    if not browser:
        raise RuntimeError("未找到 Chrome/Edge。请安装 Chrome，或设置 AGENTX_CHROME_PATH。")

    port = _free_port()
    user_data_dir = Path(tempfile.mkdtemp(prefix="agentx-browser-profile-"))
    user_data_dir.mkdir(parents=True, exist_ok=True)
    endpoint = f"http://127.0.0.1:{port}"
    args = [
        browser[0],
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_data_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-networking",
        "--remote-allow-origins=*",
        "about:blank",
    ]
    if not headed:
        args.insert(-1, "--headless=new")
    _proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               env={k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH')})
    if not _wait_for_endpoint(endpoint, timeout=15.0):
        if _proc.poll() is not None:
            raise RuntimeError("Chrome 启动失败，请检查 AGENTX_CHROME_PATH 指向的浏览器是否可用")
        raise RuntimeError("Chrome CDP 端口启动超时")
    _endpoint = endpoint
    return _endpoint


def reset_browser(headed: bool = False) -> str:
    global _proc, _endpoint
    if _proc and _proc.poll() is None:
        try:
            _proc.terminate()
            _proc.wait(timeout=3)
        except Exception:
            try:
                _proc.kill()
            except Exception:
                pass
    _proc = None
    _endpoint = ""
    return get_cdp_endpoint(headed=headed)


async def status_async() -> dict:
    """Non-blocking status check safe to call from async routes."""
    ffmpeg = shutil.which("ffmpeg")
    if not _endpoint:
        return {"ok": False, "endpoint": "", "ffmpeg": bool(ffmpeg),
                "ffmpeg_path": ffmpeg or "", "record_video": "frames_only"}
    try:
        import httpx
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(_endpoint.rstrip("/") + "/json/version")
            ok = resp.status_code == 200
    except Exception:
        ok = False
    return {
        "ok": ok, "endpoint": _endpoint if ok else "",
        "ffmpeg": bool(ffmpeg), "ffmpeg_path": ffmpeg or "",
        "record_video": "full" if ffmpeg else "frames_only",
    }


def status() -> dict:
    """Synchronous status check (may block briefly — prefer status_async)."""
    ok = bool(_endpoint and _wait_for_endpoint(_endpoint, timeout=0.5))
    ffmpeg = shutil.which("ffmpeg")
    return {
        "ok": ok,
        "endpoint": _endpoint if ok else "",
        "ffmpeg": bool(ffmpeg),
        "ffmpeg_path": ffmpeg or "",
        "record_video": "full" if ffmpeg else "frames_only",
    }
