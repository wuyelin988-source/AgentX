"""
Browser Service — 基于 CDP (Chrome DevTools Protocol) 的浏览器自动化服务。

通过 browser_runtime.py 启动的 Chrome/Edge 实例的远程调试端口进行控制，
提供导航、点击、截图、获取页面内容、表单填写等核心能力。
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
import urllib.error
from typing import Any, Optional
from logger import logger


def _cdp_send(endpoint: str, method: str, params: dict = None, timeout: float = 30) -> dict:
    """向 CDP 端点发送命令并返回结果"""
    url = f"{endpoint}/json/protocol"
    payload = json.dumps({"method": method, "params": params or {}}).encode()

    # 使用 /json/send endpoint 或直接 HTTP
    # CDP 协议需要 WebSocket，这里使用 HTTP 简化方案
    # 通过 /json/list 获取 tab，然后通过 HTTP 访问页面
    return {}


def _get_page_content_via_http(url: str, timeout: float = 15) -> str:
    """通过 HTTP 直接获取页面文本内容（降级方案）"""
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            # 尝试多种编码
            content_type = resp.headers.get("Content-Type", "")
            charset = "utf-8"
            for enc in ["charset=", "charset="]:
                idx = content_type.lower().find(enc)
                if idx >= 0:
                    charset = content_type[idx + len(enc):].strip().split(";")[0].strip('"\'')
                    break
            try:
                text = raw.decode(charset)
            except (UnicodeDecodeError, LookupError):
                text = raw.decode("utf-8", errors="replace")
            return _html_to_text(text, url)
    except Exception as e:
        logger.warning(f"HTTP 获取页面失败: {e}")
        return ""


def _html_to_text(html: str, url: str = "") -> str:
    """简单 HTML → 纯文本转换（去除标签，保留结构）"""
    # 移除 script/style
    text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.I)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.I)
    # 移除注释
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    # 块级标签转换
    for tag in ["p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "br", "hr"]:
        text = re.sub(rf"<{tag}[^>]*>", "\n", text, flags=re.I)
        text = re.sub(rf"</{tag}>", "", text, flags=re.I)
    # 移除所有剩余标签
    text = re.sub(r"<[^>]+>", "", text)
    # 解码 HTML 实体
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = text.replace("&quot;", '"').replace("&#39;", "'").replace("&nbsp;", " ")
    # 压缩空白
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _try_nodriver_import():
    """尝试导入 nodriver（如果已安装）"""
    try:
        import nodriver
        return nodriver
    except ImportError:
        return None


# ---------------------------------------------------------------------------
# 全局浏览器实例（nodriver 模式）
# ---------------------------------------------------------------------------
_nodriver_browser = None
_nodriver_tab = None


async def _ensure_nodriver():
    """确保 nodriver 浏览器实例可用"""
    global _nodriver_browser, _nodriver_tab
    if _nodriver_browser and _nodriver_tab:
        return _nodriver_browser, _nodriver_tab

    nd = _try_nodriver_import()
    if not nd:
        return None, None

    try:
        _nodriver_browser = await nd.start()
        _nodriver_tab = await _nodriver_browser.get("about:blank")
        return _nodriver_browser, _nodriver_tab
    except Exception as e:
        logger.warning(f"nodriver 启动失败: {e}")
        return None, None


# ---------------------------------------------------------------------------
# 公共 API
# ---------------------------------------------------------------------------

async def navigate_to(url: str, wait_ms: int = 3000) -> dict:
    """
    导航到指定 URL 并获取页面内容。

    优先使用 nodriver（已安装时），降级为 HTTP 直接获取。

    Args:
        url: 目标网页 URL
        wait_ms: 页面加载后等待时间（毫秒），默认3秒

    Returns:
        {"success": True, "url": str, "title": str, "content": str, "method": str}
    """
    # 方案1: nodriver
    browser, tab = await _ensure_nodriver()
    if browser and tab:
        try:
            await tab.get(url)
            if wait_ms > 0:
                await asyncio.sleep(wait_ms / 1000)
            page_html = await tab.get_content()
            title = await tab.evaluate("document.title")
            content = _html_to_text(page_html, url)
            return {
                "success": True,
                "url": url,
                "title": title or "",
                "content": content[:50000],  # 限制长度
                "method": "nodriver",
            }
        except Exception as e:
            logger.warning(f"nodriver 导航失败，降级 HTTP: {e}")

    # 方案2: HTTP 直接获取
    content = _get_page_content_via_http(url, timeout=max(wait_ms / 1000, 10))
    if content:
        return {
            "success": True,
            "url": url,
            "title": "",
            "content": content[:50000],
            "method": "http",
        }

    return {"success": False, "url": url, "error": f"无法访问 {url}"}


async def click_element(selector: str, url: str = "") -> dict:
    """
    在页面中点击指定 CSS 选择器的元素。

    需要 nodriver 支持。HTTP 模式下返回提示。

    Args:
        selector: CSS 选择器
        url: 可选，先导航到此 URL

    Returns:
        {"success": bool, "selector": str, "message": str}
    """
    browser, tab = await _ensure_nodriver()
    if not browser or not tab:
        return {
            "success": False,
            "selector": selector,
            "message": "点击操作需要 nodriver。请执行 pip install nodriver 后重试。",
        }

    try:
        if url:
            await tab.get(url)
            await asyncio.sleep(2)

        element = await tab.select(selector)
        if element:
            await element.click()
            await asyncio.sleep(1)
            return {"success": True, "selector": selector, "message": f"已点击 {selector}"}
        else:
            return {"success": False, "selector": selector, "message": f"未找到元素: {selector}"}
    except Exception as e:
        return {"success": False, "selector": selector, "message": str(e)}


async def take_screenshot(url: str = "", save_path: str = "", selector: str = "") -> dict:
    """
    截取浏览器页面截图。

    需要 nodriver 支持。

    Args:
        url: 可选，先导航到此 URL
        save_path: 截图保存路径（PNG），留空则保存到工作目录
        selector: 可选，仅截取指定元素

    Returns:
        {"success": bool, "path": str, "message": str}
    """
    browser, tab = await _ensure_nodriver()
    if not browser or not tab:
        return {
            "success": False,
            "message": "截图需要 nodriver。请执行 pip install nodriver 后重试。",
        }

    import os
    if not save_path:
        save_path = os.path.join(os.getcwd(), f"screenshot_{int(time.time())}.png")

    try:
        if url:
            await tab.get(url)
            await asyncio.sleep(3)

        if selector:
            element = await tab.select(selector)
            if element:
                screenshot_bytes = await element.save_screenshot(save_path)
            else:
                return {"success": False, "message": f"未找到元素: {selector}"}
        else:
            screenshot_bytes = await tab.save_screenshot(save_path)

        return {"success": True, "path": save_path, "message": f"截图已保存到 {save_path}"}
    except Exception as e:
        return {"success": False, "message": str(e)}


async def fill_form(selector: str, value: str, url: str = "") -> dict:
    """
    在输入框中填写内容。

    Args:
        selector: CSS 选择器（输入框）
        value: 要填写的值
        url: 可选，先导航到此 URL
    """
    browser, tab = await _ensure_nodriver()
    if not browser or not tab:
        return {"success": False, "message": "表单填写需要 nodriver"}

    try:
        if url:
            await tab.get(url)
            await asyncio.sleep(2)
        element = await tab.select(selector)
        if element:
            await element.send_keys(value)
            return {"success": True, "selector": selector, "message": f"已填写 {selector}"}
        return {"success": False, "selector": selector, "message": f"未找到元素: {selector}"}
    except Exception as e:
        return {"success": False, "message": str(e)}


async def get_page_text(url: str, wait_ms: int = 3000) -> dict:
    """获取页面纯文本内容（navigate_to 的快捷封装）"""
    result = await navigate_to(url, wait_ms)
    return {"success": result.get("success", False), "content": result.get("content", "")}


async def execute_js(code: str, url: str = "") -> dict:
    """在页面中执行 JavaScript"""
    browser, tab = await _ensure_nodriver()
    if not browser or not tab:
        return {"success": False, "message": "JS执行需要 nodriver"}

    try:
        if url:
            await tab.get(url)
            await asyncio.sleep(2)
        result = await tab.evaluate(code)
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "message": str(e)}


async def close_browser():
    """关闭浏览器实例"""
    global _nodriver_browser, _nodriver_tab
    if _nodriver_browser:
        try:
            _nodriver_browser.stop()
        except Exception:
            pass
    _nodriver_browser = None
    _nodriver_tab = None


# 需要在文件顶部导入 asyncio（nodriver 需要）
import asyncio
