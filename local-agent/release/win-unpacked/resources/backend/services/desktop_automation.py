"""
Agent X - 桌面自动化服务
鼠标键盘、窗口管理、截图OCR、剪贴板、语音、进程管理
"""

import asyncio
import os
import time
import tempfile
from pathlib import Path
from typing import Any

from logger import logger

# ============================================================
# 鼠标键盘 (pyautogui)
# ============================================================

try:
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.05
    HAS_PYAUTOGUI = True
except ImportError:
    HAS_PYAUTOGUI = False

try:
    import pygetwindow as gw
    HAS_PYGETWINDOW = True
except ImportError:
    HAS_PYGETWINDOW = False

try:
    import pyperclip
    HAS_PYPERCLIP = True
except ImportError:
    HAS_PYPERCLIP = False

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

try:
    import easyocr
    HAS_EASYOCR = True
    _ocr_reader = None
except ImportError:
    HAS_EASYOCR = False

try:
    import edge_tts
    HAS_EDGE_TTS = True
except ImportError:
    HAS_EDGE_TTS = False


def _ensure_pyautogui():
    if not HAS_PYAUTOGUI:
        raise RuntimeError("pyautogui 未安装，请执行: pip install pyautogui")


def _ensure_pygetwindow():
    if not HAS_PYGETWINDOW:
        raise RuntimeError("pygetwindow 未安装，请执行: pip install pygetwindow")


# ============================================================
# 屏幕信息
# ============================================================

def get_screen_info() -> dict:
    _ensure_pyautogui()
    w, h = pyautogui.size()
    pos = pyautogui.position()
    return {
        "width": w,
        "height": h,
        "mouse_x": pos.x,
        "mouse_y": pos.y,
        "mouse_on_screen": 0 <= pos.x < w and 0 <= pos.y < h,
    }


# ============================================================
# 鼠标操作
# ============================================================

def mouse_move(x: int, y: int, duration: float = 0.2) -> dict:
    _ensure_pyautogui()
    pyautogui.moveTo(x, y, duration=duration)
    return {"x": x, "y": y, "status": "moved"}


def mouse_click(x: int | None = None, y: int | None = None,
                button: str = "left", clicks: int = 1) -> dict:
    _ensure_pyautogui()
    if x is not None and y is not None:
        pyautogui.click(x, y, clicks=clicks, button=button)
    else:
        pyautogui.click(clicks=clicks, button=button)
    pos = pyautogui.position()
    return {"x": pos.x, "y": pos.y, "button": button, "clicks": clicks, "status": "clicked"}


def mouse_double_click(x: int | None = None, y: int | None = None) -> dict:
    return mouse_click(x, y, clicks=2)


def mouse_right_click(x: int | None = None, y: int | None = None) -> dict:
    return mouse_click(x, y, button="right")


def mouse_drag(start_x: int, start_y: int, end_x: int, end_y: int,
               duration: float = 0.3, button: str = "left") -> dict:
    _ensure_pyautogui()
    pyautogui.moveTo(start_x, start_y, duration=0.1)
    pyautogui.drag(end_x - start_x, end_y - start_y, duration=duration, button=button)
    return {
        "from": {"x": start_x, "y": start_y},
        "to": {"x": end_x, "y": end_y},
        "status": "dragged",
    }


def mouse_scroll(clicks: int, x: int | None = None, y: int | None = None) -> dict:
    _ensure_pyautogui()
    if x is not None and y is not None:
        pyautogui.moveTo(x, y, duration=0.1)
    pyautogui.scroll(clicks)
    return {"clicks": clicks, "status": "scrolled"}


# ============================================================
# 键盘操作
# ============================================================

def keyboard_type(text: str, interval: float = 0.01) -> dict:
    _ensure_pyautogui()
    pyautogui.write(text, interval=interval)
    return {"text_length": len(text), "status": "typed"}


def keyboard_press(keys: str | list[str]) -> dict:
    _ensure_pyautogui()
    if isinstance(keys, str):
        keys = [keys]
    pyautogui.hotkey(*keys)
    return {"keys": keys, "status": "pressed"}


def keyboard_hotkey(*keys: str) -> dict:
    _ensure_pyautogui()
    pyautogui.hotkey(*keys)
    return {"keys": list(keys), "status": "pressed"}


# ============================================================
# 剪贴板
# ============================================================

def clipboard_get() -> dict:
    if not HAS_PYPERCLIP:
        raise RuntimeError("pyperclip 未安装")
    text = pyperclip.paste()
    return {"text": text, "length": len(text) if text else 0}


def clipboard_set(text: str) -> dict:
    if not HAS_PYPERCLIP:
        raise RuntimeError("pyperclip 未安装")
    pyperclip.copy(text)
    return {"length": len(text), "status": "copied"}


# ============================================================
# 窗口管理
# ============================================================

def window_list() -> list[dict]:
    _ensure_pygetwindow()
    windows = gw.getAllWindows()
    result = []
    for w in windows:
        if w.title.strip():
            try:
                result.append({
                    "title": w.title,
                    "left": w.left,
                    "top": w.top,
                    "width": w.width,
                    "height": w.height,
                    "is_active": w.isActive,
                    "is_minimized": w.isMinimized,
                    "is_maximized": w.isMaximized,
                })
            except Exception:
                continue
    return result


def window_focus(title: str) -> dict:
    _ensure_pygetwindow()
    try:
        wins = gw.getWindowsWithTitle(title)
        if not wins:
            all_wins = gw.getAllWindows()
            for w in all_wins:
                if title.lower() in w.title.lower():
                    wins = [w]
                    break
        if not wins:
            return {"error": f"未找到包含 '{title}' 的窗口", "status": "not_found"}
        w = wins[0]
        if w.isMinimized:
            w.restore()
        w.activate()
        return {"title": w.title, "status": "focused"}
    except Exception as e:
        return {"error": str(e), "status": "failed"}


def window_move(title: str, x: int, y: int, width: int | None = None,
                height: int | None = None) -> dict:
    _ensure_pygetwindow()
    try:
        wins = gw.getWindowsWithTitle(title)
        if not wins:
            return {"error": f"未找到窗口 '{title}'", "status": "not_found"}
        w = wins[0]
        w.moveTo(x, y)
        if width and height:
            w.resizeTo(width, height)
        return {"title": w.title, "left": w.left, "top": w.top,
                "width": w.width, "height": w.height, "status": "moved"}
    except Exception as e:
        return {"error": str(e), "status": "failed"}


def window_minimize(title: str) -> dict:
    _ensure_pygetwindow()
    try:
        wins = gw.getWindowsWithTitle(title)
        if wins:
            wins[0].minimize()
            return {"title": title, "status": "minimized"}
        return {"error": f"未找到窗口 '{title}'", "status": "not_found"}
    except Exception as e:
        return {"error": str(e), "status": "failed"}


def window_close(title: str) -> dict:
    _ensure_pygetwindow()
    try:
        wins = gw.getWindowsWithTitle(title)
        if wins:
            wins[0].close()
            return {"title": title, "status": "closed"}
        return {"error": f"未找到窗口 '{title}'", "status": "not_found"}
    except Exception as e:
        return {"error": str(e), "status": "failed"}


# ============================================================
# 截图 + OCR
# ============================================================

def screenshot(region: tuple[int, int, int, int] | None = None,
               save_path: str | None = None) -> dict:
    _ensure_pyautogui()
    img = pyautogui.screenshot(region=region)
    if save_path:
        img.save(save_path)
        return {"path": save_path, "size": os.path.getsize(save_path),
                "width": img.width, "height": img.height, "status": "saved"}
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    img.save(tmp.name)
    return {"path": tmp.name, "size": os.path.getsize(tmp.name),
            "width": img.width, "height": img.height, "status": "captured"}


def screenshot_to_base64(region: tuple[int, int, int, int] | None = None) -> str:
    import base64
    import io
    _ensure_pyautogui()
    img = pyautogui.screenshot(region=region)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


async def ocr_image(image_path: str, lang: list[str] | None = None) -> dict:
    if not HAS_EASYOCR:
        return {"error": "easyocr 未安装", "text": ""}
    global _ocr_reader
    if _ocr_reader is None:
        _ocr_reader = easyocr.Reader(lang or ["ch_sim", "en"], gpu=False)
    results = _ocr_reader.readtext(image_path)
    text_lines = []
    for bbox, text, confidence in results:
        text_lines.append({
            "text": text,
            "confidence": round(confidence, 3),
            "bbox": [[int(p[0]), int(p[1])] for p in bbox],
        })
    full_text = "\n".join(t["text"] for t in text_lines)
    return {"text": full_text, "lines": text_lines, "count": len(text_lines)}


async def screenshot_ocr(region: tuple[int, int, int, int] | None = None) -> dict:
    result = screenshot(region=region)
    ocr_result = await ocr_image(result["path"])
    return {**result, **ocr_result}


# ============================================================
# 语音（TTS）
# ============================================================

async def text_to_speech(text: str, voice: str = "zh-CN-XiaoxiaoNeural",
                         rate: str = "+0%", save_path: str | None = None) -> dict:
    if not HAS_EDGE_TTS:
        return {"error": "edge-tts 未安装", "status": "failed"}
    if not save_path:
        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        save_path = tmp.name
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(save_path)
    return {"path": save_path, "text_length": len(text),
            "voice": voice, "status": "saved"}


# ============================================================
# 进程管理
# ============================================================

def process_list(filter_keyword: str | None = None) -> list[dict]:
    if not HAS_PSUTIL:
        raise RuntimeError("psutil 未安装")
    result = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "status"]):
        try:
            info = proc.info
            if filter_keyword and filter_keyword.lower() not in info["name"].lower():
                continue
            result.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu": info["cpu_percent"],
                "memory": round(info["memory_percent"], 1) if info["memory_percent"] else 0,
                "status": info["status"],
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return sorted(result, key=lambda x: x["memory"], reverse=True)[:50]


def process_kill(pid: int) -> dict:
    if not HAS_PSUTIL:
        raise RuntimeError("psutil 未安装")
    try:
        proc = psutil.Process(pid)
        name = proc.name()
        proc.terminate()
        return {"pid": pid, "name": name, "status": "terminated"}
    except psutil.NoSuchProcess:
        return {"error": f"进程 {pid} 不存在", "status": "not_found"}
    except psutil.AccessDenied:
        return {"error": f"无权限终止进程 {pid}", "status": "denied"}


# ============================================================
# 综合 API
# ============================================================

async def execute_action(action: str, params: dict[str, Any] | None = None) -> dict:
    params = params or {}
    try:
        if action == "get_screen_info":
            return get_screen_info()
        elif action == "mouse_move":
            return mouse_move(params.get("x", 0), params.get("y", 0),
                              params.get("duration", 0.2))
        elif action == "mouse_click":
            return mouse_click(params.get("x"), params.get("y"),
                               params.get("button", "left"),
                               params.get("clicks", 1))
        elif action == "mouse_double_click":
            return mouse_double_click(params.get("x"), params.get("y"))
        elif action == "mouse_right_click":
            return mouse_right_click(params.get("x"), params.get("y"))
        elif action == "mouse_drag":
            return mouse_drag(params["start_x"], params["start_y"],
                              params["end_x"], params["end_y"],
                              params.get("duration", 0.3),
                              params.get("button", "left"))
        elif action == "mouse_scroll":
            return mouse_scroll(params.get("clicks", 1),
                                params.get("x"), params.get("y"))
        elif action == "keyboard_type":
            return keyboard_type(params.get("text", ""),
                                 params.get("interval", 0.01))
        elif action == "keyboard_press":
            return keyboard_press(params.get("keys", []))
        elif action == "keyboard_hotkey":
            return keyboard_hotkey(*params.get("keys", []))
        elif action == "clipboard_get":
            return clipboard_get()
        elif action == "clipboard_set":
            return clipboard_set(params.get("text", ""))
        elif action == "window_list":
            return {"windows": window_list()}
        elif action == "window_focus":
            return window_focus(params.get("title", ""))
        elif action == "window_move":
            return window_move(params.get("title", ""),
                               params.get("x", 0), params.get("y", 0),
                               params.get("width"), params.get("height"))
        elif action == "window_minimize":
            return window_minimize(params.get("title", ""))
        elif action == "window_close":
            return window_close(params.get("title", ""))
        elif action == "screenshot":
            return screenshot(params.get("region"))
        elif action == "screenshot_base64":
            return {"image_base64": screenshot_to_base64(params.get("region")),
                    "status": "captured"}
        elif action == "get_mouse_position":
            pos = pyautogui.position()
            return {"x": pos.x, "y": pos.y, "on_screen": pyautogui.onScreen(pos.x, pos.y)}
        elif action == "get_mouse_pos":
            pos = pyautogui.position()
            return {"x": pos.x, "y": pos.y, "on_screen": pyautogui.onScreen(pos.x, pos.y)}
        elif action == "mouse_pos":
            pos = pyautogui.position()
            return {"x": pos.x, "y": pos.y, "on_screen": pyautogui.onScreen(pos.x, pos.y)}
        elif action == "cursor_position":
            pos = pyautogui.position()
            return {"x": pos.x, "y": pos.y, "on_screen": pyautogui.onScreen(pos.x, pos.y)}
        elif action == "cursor_pos":
            pos = pyautogui.position()
            return {"x": pos.x, "y": pos.y, "on_screen": pyautogui.onScreen(pos.x, pos.y)}
        elif action == "mouse_position":
            pos = pyautogui.position()
            return {"x": pos.x, "y": pos.y, "on_screen": pyautogui.onScreen(pos.x, pos.y)}
        elif action == "clipboard_read":
            return clipboard_get()
        elif action == "ocr":
            return await screenshot_ocr(params.get("region"))
        elif action == "screenshot_ocr":
            return await screenshot_ocr(params.get("region"))
        elif action == "ocr_image":
            return await ocr_image(params.get("path", ""),
                                   params.get("lang"))
        elif action == "text_to_speech":
            return await text_to_speech(
                params.get("text", ""),
                params.get("voice", "zh-CN-XiaoxiaoNeural"),
                params.get("rate", "+0%"),
                params.get("save_path"),
            )
        elif action == "process_list":
            return {"processes": process_list(params.get("filter"))}
        elif action == "process_kill":
            return process_kill(params.get("pid", 0))
        else:
            return {"error": f"未知操作: {action}", "status": "error"}
    except Exception as e:
        logger.error(f"Desktop action '{action}' failed: {e}")
        return {"error": str(e), "status": "error"}
