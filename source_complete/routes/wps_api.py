"""WPS 状态检查 API 路由 + 端口工具函数"""

from fastapi import APIRouter, HTTPException
import asyncio
import os, sys, time, json, base64, subprocess as _sp
import config
from pathlib import Path
from config import log_warn, get_wps_sid, BACKEND_PORT

router = APIRouter(prefix="/api", tags=["wps"])

@router.get("/wps/status")
async def wps_status():
    """Check WPS credential and a low-risk cloud API."""
    sid = get_wps_sid()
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
    # Session freshness
    session_age_sec = None
    if synced_at:
        try:
            session_age_sec = time.time() - float(synced_at)
        except (ValueError, TypeError):
            pass
    if not sid:
        return {
            "ok": False,
            "credential": False,
            "api_ok": False,
            "reason": "missing_cookie",
            "source": source,
            "synced_at": synced_at,
            "cookie_count": cookie_count,
            "session_age_sec": session_age_sec,
            "message": "未检测到 WPS 登录凭证，请先登录 WPS/金山文档。",
        }
    try:
        scripts_dir = Path(__file__).resolve().parent / "skills" / "builtin" / "wps_docs" / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        # B14: pre-check kdocs module availability
        try:
            import importlib
            _kdocs = importlib.import_module("kdocs")
            result = await asyncio.to_thread(_kdocs.list_latest_items, page_size=3)
        except (ImportError, ModuleNotFoundError):
            result = {"success": False, "items": []}
        except Exception:
            result = {"success": False, "items": []}
        if result.get("success"):
            stale = session_age_sec and session_age_sec > 86400  # >24h
            return {
                "ok": True,
                "credential": True,
                "api_ok": True,
                "reason": "ok",
                "source": source,
                "synced_at": synced_at,
                "cookie_count": cookie_count,
                "expires_at": meta.get("expiresAt"),
                "session_age_sec": session_age_sec,
                "stale_warning": "WPS 凭证已同步超过 24 小时，可能即将过期" if stale else None,
                "message": "WPS 云文档连接正常。" if not stale else "WPS 云文档连接正常，但凭证较旧，建议重新同步。",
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
            "session_age_sec": session_age_sec,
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
            "session_age_sec": session_age_sec,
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

