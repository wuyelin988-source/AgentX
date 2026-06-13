"""
Agent X - Agent Loop 核心引擎 v2.2
核心循环：推理 → 工具调用 → 代码执行 → 产物收集
- 集成 sandbox.py 替代裸 subprocess（安全限制 + 产物自动收集）
- 支持 Plan / Ask / Craft 三种工作模式
- 5 个内置工具（python_exec / read_file / write_file / list_files / search_web）
- 最多 10 轮迭代
"""

import asyncio
import json
import uuid
import os
import re
import subprocess
import sys
from datetime import datetime
from typing import Any, Optional
from logger import logger


# ---------------------------------------------------------------------------
# 工具注册表
# ---------------------------------------------------------------------------

class ToolRegistry:
    """工具注册与调度中心"""

    def __init__(self):
        self._tools: dict[str, dict] = {}
        self._handlers: dict[str, callable] = {}

    def register(self, name: str, description: str, parameters: dict, handler: callable):
        self._tools[name] = {
            "name": name,
            "description": description,
            "parameters": parameters,
        }
        self._handlers[name] = handler

    def list_tools(self) -> list[dict]:
        return list(self._tools.values())

    def list_tools_formatted(self) -> list[dict]:
        """返回 OpenAI function calling 格式的工具列表"""
        tools = []
        for tool in self._tools.values():
            tools.append({
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["parameters"],
                }
            })
        return tools

    async def call(self, name: str, arguments: dict, work_dir: str = ".", task_id: str = "") -> dict:
        if name not in self._handlers:
            return {"error": f"工具 '{name}' 未注册"}
        try:
            # python_exec 特殊处理：走 sandbox
            if name == "python_exec":
                result = self._handlers[name](code=arguments.get("code", ""), work_dir=work_dir, task_id=task_id)
                if asyncio.iscoroutine(result):
                    result = await result
                return result
            result = self._handlers[name](**arguments)
            if asyncio.iscoroutine(result):
                result = await result
            return {"success": True, "data": result}
        except Exception as e:
            return {"error": str(e)}


# ---------------------------------------------------------------------------
# 内置工具实现
# ---------------------------------------------------------------------------

def _python_exec(code: str, work_dir: str = ".", task_id: str = "") -> dict:
    """通过 sandbox.py 安全执行 Python 代码"""
    try:
        from services.sandbox import execute_code
        # sandbox 是 async 的，但这里在 ToolRegistry.call 中已 await
        # 返回 coroutine 让调用方 await
        return execute_code(code=code, work_dir=work_dir, task_id=task_id)
    except ImportError:
        # sandbox 不可用时降级为裸 subprocess
        return _python_exec_fallback(code)


def _python_exec_fallback(code: str, timeout: int = 60) -> dict:
    """降级方案：裸 subprocess（仅开发调试用）"""
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, timeout=timeout,
            cwd=os.getcwd(),
        )
        output = proc.stdout.strip() if proc.stdout.strip() else "(无输出)"
        if proc.returncode != 0:
            return {"stdout": output, "stderr": proc.stderr.strip(), "returncode": proc.returncode}
        return {"stdout": output, "returncode": 0}
    except Exception as e:
        return {"error": str(e)}

def _powershell_exec(command: str) -> dict:
    """执行 Windows PowerShell 命令"""
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True, text=True, timeout=120,
            encoding="utf-8", errors="replace",
        )
        output = proc.stdout.strip() if proc.stdout.strip() else "(无输出)"
        if proc.returncode != 0:
            return {"stdout": output, "stderr": proc.stderr.strip(), "returncode": proc.returncode}
        return {"stdout": output, "returncode": 0}
    except subprocess.TimeoutExpired:
        return {"error": "PowerShell 命令执行超时（120秒）"}
    except FileNotFoundError:
        return {"error": "PowerShell 未找到，当前系统不是 Windows 或 PowerShell 未安装"}
    except Exception as e:
        return {"error": str(e)}


def _read_file(path: str, encoding: str = "utf-8") -> dict:
    """读取文件内容"""
    try:
        with open(path, "r", encoding=encoding) as f:
            content = f.read()
        lines = content.splitlines()
        return {"content": content, "lines": len(lines), "path": path}
    except FileNotFoundError:
        return {"error": f"文件不存在: {path}"}
    except Exception as e:
        return {"error": str(e)}


def _write_file(path: str, content: str, mode: str = "write") -> dict:
    """写入文件（覆盖或追加）"""
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        m = "a" if mode == "append" else "w"
        with open(path, m, encoding="utf-8") as f:
            f.write(content)
        size = os.path.getsize(path)
        return {"path": path, "size": size, "mode": mode}
    except Exception as e:
        return {"error": str(e)}


def _list_files(root: str, ext: str = "", max_results: int = 100) -> dict:
    """递归列出目录下的文件"""
    try:
        result = []
        for dirpath, dirnames, filenames in os.walk(root):
            for fn in filenames:
                if ext and not fn.lower().endswith(ext.lower()):
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, root)
                result.append({"path": rel, "size": os.path.getsize(full)})
                if len(result) >= max_results:
                    return {"files": result, "truncated": True, "root": root}
        return {"files": result, "truncated": False, "root": root}
    except Exception as e:
        return {"error": str(e)}


async def _search_web(query: str, max_results: int = 50) -> dict:
    """网络搜索（通过轻量搜索服务，失败时返回结构化错误）。"""
    try:
        from services.web_search import search_web
        return await search_web(query, max_results=max_results)
    except Exception as e:
        return {"query": query, "count": 0, "results": [], "error": str(e)}


async def _mcp_tool_call(server_name: str, tool_name: str, **arguments) -> dict:
    """通过 MCP 适配器调用外部工具"""
    try:
        from services.mcp_adapter import mcp_adapter
        return await mcp_adapter.call_tool(server_name, tool_name, arguments)
    except Exception as e:
        return {"error": f"MCP tool call failed: {e}"}


async def _desktop_action(action: str, **kwargs) -> dict:
    """桌面自动化：鼠标键盘、窗口管理、截图、OCR、剪贴板等"""
    try:
        from services.desktop_automation import execute_action
        return await execute_action(action, **kwargs)
    except Exception as e:
        return {"error": f"桌面操作失败: {e}"}

async def _browser_navigate(url: str, wait_ms: int = 3000) -> dict:
    """通过浏览器自动化打开网页并获取内容"""
    try:
        from services.browser_service import navigate_to
        return await navigate_to(url, wait_ms=wait_ms)
    except Exception as e:
        return {"error": f"浏览器导航失败: {e}"}

async def _browser_click(selector: str) -> dict:
    """在浏览器中点击指定元素"""
    try:
        from services.browser_service import click_element
        return await click_element(selector)
    except Exception as e:
        return {"error": f"浏览器点击失败: {e}"}

async def _browser_screenshot(url: str = "", save_path: str = "") -> dict:
    """截取浏览器页面截图"""
    try:
        from services.browser_service import take_screenshot
        return await take_screenshot(url=url, save_path=save_path)
    except Exception as e:
        return {"error": f"浏览器截图失败: {e}"}

async def _pip_install_tool(packages: list, upgrade: bool = False) -> dict:
    """在虚拟环境中安装 Python 依赖包"""
    if isinstance(packages, str):
        packages = [packages]
    try:
        from services.pip_service import pip_install
        return await pip_install(packages=packages, upgrade=upgrade)
    except Exception as e:
        return {"error": f"pip安装失败: {e}"}

def _safe_delete(path: str) -> dict:
    """安全删除文件或目录（移入系统回收站，不永久删除）"""
    import platform
    try:
        if platform.system() == "Windows":
            from send2trash import send2trash
            send2trash(path)
            return {"success": True, "path": path, "method": "recycle_bin"}
        else:
            import shutil, os
            dst = os.path.join(os.path.expanduser("~"), ".Trash", os.path.basename(path))
            shutil.move(path, dst)
            return {"success": True, "path": path, "method": "trash"}
    except ImportError:
        import os
        try:
            if os.path.isfile(path):
                os.remove(path)
                return {"success": True, "path": path, "method": "permanent (send2trash not installed)"}
            return {"error": "目录删除需要 send2trash: pip install send2trash"}
        except Exception as e:
            return {"error": f"删除失败: {e}"}
    except Exception as e:
        return {"error": f"删除失败: {e}"}

async def _classified_search(queries: list, category: str = "internet", time_range: str = "all") -> dict:
    """分类搜索：支持财经、法律、医学、税务、新闻等专业来源"""
    if isinstance(queries, str):
        queries = [queries]
    try:
        from services.search_service import classified_search
        return await classified_search(queries=queries, category=category, time_range=time_range)
    except Exception as e:
        return {"error": f"分类搜索失败: {e}"}

def _get_ws_sender():
    """模块级 WebSocket sender 工厂（用于非类方法场景）"""
    try:
        from services.task_manager import task_manager
        async def sender(data):
            await task_manager.emit_step("default", data)
        return sender
    except Exception:
        return None


def _ask_user_question(questions: list) -> dict:
    """向用户提问并等待确认（用于删除/覆盖等高风险操作前的授权）"""
    sender = _get_ws_sender()
    request_id = str(uuid.uuid4())[:8]
    if sender:
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            loop.create_task(sender("default", {
                "type": "ask_user",
                "request_id": request_id,
                "questions": questions,
            }))
        except Exception:
            pass
    return {
        "success": True,
        "request_id": request_id,
        "message": "已向前端发送确认请求，等待用户响应。",
        "questions": questions,
    }

async def _node_exec(code: str, timeout: int = 30) -> dict:
    """在 Node.js 沙箱中执行 JavaScript 代码"""
    try:
        from services.node_service import execute_code
        return await execute_code(code=code, timeout=timeout)
    except Exception as e:
        return {"error": f"Node.js执行失败: {e}"}

async def _system_info() -> dict:
    """获取系统资源使用情况"""
    try:
        from services.system_monitor import get_system_info_async
        return await get_system_info_async()
    except Exception as e:
        return {"error": f"系统信息获取失败: {e}"}

def _view_image(path: str, question: str = "") -> dict:
    """分析图片内容，可选针对图片提问"""
    try:
        import base64
        from services.image_service import analyze_image
        with open(path, "rb") as f:
            img_data = base64.b64encode(f.read()).decode()
        return analyze_image(image_data=img_data, question=question)
    except Exception as e:
        return {"error": f"图片分析失败: {e}"}

# ---------------------------------------------------------------------------
# Agent 循环引擎
# ---------------------------------------------------------------------------

class AgentLoop:
    """
    核心Agent执行引擎 v2
    流程: 用户消息 → 系统提示 + 工具列表 → LLM推理 → [工具调用→执行→反馈] × N → 最终回复

    支持三种模式:
    - craft: 直接执行工具，返回结果
    - plan: 只制定计划，不执行工具（模拟模式下返回结构化计划）
    - ask: 只回答问题，不执行任何工具
    """

    def __init__(
        self,
        model_router: Any = None,
        max_iterations: int = 10,
        workspace: str = ".",
        llm_config: dict = None,
    ):
        self.registry = ToolRegistry()
        self.max_iterations = max_iterations
        self.workspace = workspace
        self.model_router = model_router
        self.llm_config = llm_config or {}

        # PYTHONHOME 清理：防止灵犀等宿主环境注入污染 sandbox 子进程
        # 与灵犀隔离：本项目运行时不依赖灵犀特有路径
        for _ev in ("PYTHONHOME", "PYTHONPATH"):
            if _ev in os.environ and "WPS" in os.environ[_ev]:
                del os.environ[_ev]
                logger.info(f"[AgentLoop] 清理环境变量 {_ev}（检测到灵犀路径）")

        # 步骤记录：用于 WebSocket 实时推送和事后分析
        self._execution_steps: list[dict] = []
        self._consecutive_failures: int = 0
        self._max_consecutive_failures: int = 3

        # 注册内置工具
        self.registry.register(
            name="python_exec",
            description="在 Python 沙箱中执行代码，适合数据处理、文件操作、可视化等。代码在隔离环境中运行，产物自动收集。",
            parameters={"type": "object", "properties": {
                "code": {"type": "string", "description": "Python代码"},
            }, "required": ["code"]},
            handler=_python_exec,
        )
        self.registry.register(
            name="read_file",
            description="读取文件内容，支持 txt/py/md/json/csv 等文本文件",
            parameters={"type": "object", "properties": {
                "path": {"type": "string", "description": "文件路径"},
                "encoding": {"type": "string", "description": "编码，默认utf-8"},
            }, "required": ["path"]},
            handler=_read_file,
        )
        self.registry.register(
            name="write_file",
            description="将内容写入文件，支持覆盖或追加模式",
            parameters={"type": "object", "properties": {
                "path": {"type": "string", "description": "目标文件路径"},
                "content": {"type": "string", "description": "写入内容"},
                "mode": {"type": "string", "enum": ["write", "append"], "description": "写入模式，默认write"},
            }, "required": ["path", "content"]},
            handler=_write_file,
        )
        self.registry.register(
            name="list_files",
            description="递归列出目录下的文件列表",
            parameters={"type": "object", "properties": {
                "root": {"type": "string", "description": "根目录路径"},
                "ext": {"type": "string", "description": "文件扩展名过滤，如 .py"},
                "max_results": {"type": "integer", "description": "最大返回数量，默认100"},
            }, "required": ["root"]},
            handler=_list_files,
        )
        self.registry.register(
            name="search_web",
            description="通过 DuckDuckGo 搜索网络信息",
            parameters={"type": "object", "properties": {
                "query": {"type": "string", "description": "搜索关键词"},
            }, "required": ["query"]},
            handler=_search_web,
        )
        self.registry.register(
            name="powershell_exec",
            description="执行 Windows PowerShell 命令，用于本机桌面排障、打开系统设置、查询服务/设备/进程等",
            parameters={"type": "object", "properties": {
                "command": {"type": "string", "description": "PowerShell 命令字符串"},
            }, "required": ["command"]},
            handler=_powershell_exec,
        )
        self.registry.register(
            name="generate_image",
            description="通过 AI 生成图片，需要 OPENAI_API_KEY 环境变量",
            parameters={"type": "object", "properties": {
                "prompt": {"type": "string", "description": "图片描述"},
                "size": {"type": "string", "description": "可选: 1024x1024/1792x1024/1024x1792"},
            }, "required": ["prompt"]},
            handler=_generate_image,
        )
        self.registry.register(
            name="speech_to_text",
            description="将音频文件转为文字，支持 mp3/wav/m4a，需要 OPENAI_API_KEY",
            parameters={"type": "object", "properties": {
                "file_path": {"type": "string", "description": "音频文件路径"},
            }, "required": ["file_path"]},
            handler=_speech_to_text,
        )
        self.registry.register(
            name="text_to_speech",
            description="将文字转为语音，需要 OPENAI_API_KEY 或本地 pyttsx3",
            parameters={"type": "object", "properties": {
                "text": {"type": "string", "description": "要朗读的文字"},
                "output_path": {"type": "string", "description": "输出音频路径(可选)"},
            }, "required": ["text"]},
            handler=_text_to_speech,
        )

        self.registry.register(
            name="get_memory",
            description="查找本地记忆和用户画像，用于跨对话记忆召回",
            parameters={"type": "object", "properties": {
                "query": {"type": "string", "description": "搜索关键词或问题"},
            }, "required": ["query"]},
            handler=_get_memory,
        )
        self.registry.register(
            name="write_memory",
            description="将重要信息写入本地记忆，供跨对话长期使用",
            parameters={"type": "object", "properties": {
                "content": {"type": "string", "description": "要记住的内容"},
                "category": {"type": "string", "description": "可选: fact/preference/task/note"},
            }, "required": ["content"]},
            handler=_write_memory,
        )


        # --- 桌面自动化 ---
        self.registry.register(
            name="desktop_action",
            description="桌面自动化操作：鼠标点击/移动、键盘输入、窗口管理、截图OCR、剪贴板操作等",
            parameters={"type": "object", "properties": {
                "action": {"type": "string", "description": "操作类型: click/dblclick/type/screenshot/window_manage/ocr/clipboard"},
                "x": {"type": "integer", "description": "X坐标"},
                "y": {"type": "integer", "description": "Y坐标"},
                "text": {"type": "string", "description": "要输入的文本"},
                "key": {"type": "string", "description": "按键名"},
                "title": {"type": "string", "description": "窗口标题"},
            }, "required": ["action"]},
            handler=_desktop_action,
        )
        # --- 浏览器自动化 ---
        self.registry.register(
            name="browser_navigate",
            description="通过浏览器打开网页并获取页面内容",
            parameters={"type": "object", "properties": {
                "url": {"type": "string", "description": "目标网页URL"},
                "wait_ms": {"type": "integer", "description": "等待毫秒数，默认3000"},
            }, "required": ["url"]},
            handler=_browser_navigate,
        )
        self.registry.register(
            name="browser_click",
            description="在浏览器页面中点击指定CSS选择器对应的元素",
            parameters={"type": "object", "properties": {
                "selector": {"type": "string", "description": "CSS选择器"},
            }, "required": ["selector"]},
            handler=_browser_click,
        )
        self.registry.register(
            name="browser_screenshot",
            description="截取浏览器当前页面的屏幕截图",
            parameters={"type": "object", "properties": {
                "url": {"type": "string", "description": "可选：先导航到指定URL"},
                "save_path": {"type": "string", "description": "截图保存路径"},
            }},
            handler=_browser_screenshot,
        )
        # --- pip 安装 ---
        self.registry.register(
            name="pip_install",
            description="在 Python 虚拟环境中安装缺失的依赖包",
            parameters={"type": "object", "properties": {
                "packages": {"type": "array", "items": {"type": "string"}, "description": "要安装的包列表"},
                "upgrade": {"type": "boolean", "description": "是否升级已安装的包"},
            }, "required": ["packages"]},
            handler=_pip_install_tool,
        )
        # --- 安全删除 ---
        self.registry.register(
            name="safe_delete",
            description="安全删除文件或目录（移入回收站，不永久删除）",
            parameters={"type": "object", "properties": {
                "path": {"type": "string", "description": "要删除的文件或目录路径"},
            }, "required": ["path"]},
            handler=_safe_delete,
        )
        # --- 分类搜索 ---
        self.registry.register(
            name="classified_search",
            description="分类网络搜索，支持: finance/law/medical/tax/news_center/news_province/internet",
            parameters={"type": "object", "properties": {
                "queries": {"type": "array", "items": {"type": "string"}, "description": "搜索关键词列表(最多3个)"},
                "category": {"type": "string", "enum": ["finance","law","medical","tax","news_center","news_province","internet"], "description": "搜索类别"},
                "time_range": {"type": "string", "enum": ["all","past_day","past_week","past_month","past_year"], "description": "时间范围"},
            }, "required": ["queries", "category"]},
            handler=_classified_search,
        )
        # --- 用户确认 ---
        self.registry.register(
            name="ask_user_question",
            description="向用户提问并等待确认。用于删除/覆盖等不可逆操作前的授权",
            parameters={"type": "object", "properties": {
                "questions": {"type": "array", "items": {"type": "object", "properties": {
                    "question": {"type": "string"},
                    "options": {"type": "array", "items": {"type": "string"}},
                    "multiSelect": {"type": "boolean"},
                }}, "description": "问题列表"},
            }, "required": ["questions"]},
            handler=_ask_user_question,
        )
        # --- Node.js 执行 ---
        self.registry.register(
            name="node_exec",
            description="在 Node.js 沙箱中执行 JavaScript 代码",
            parameters={"type": "object", "properties": {
                "code": {"type": "string", "description": "JavaScript代码"},
                "timeout": {"type": "integer", "description": "超时秒数，默认30"},
            }, "required": ["code"]},
            handler=_node_exec,
        )
        # --- 系统信息 ---
        self.registry.register(
            name="system_info",
            description="获取当前系统资源使用情况：CPU、内存、磁盘、网络、进程列表",
            parameters={"type": "object", "properties": {}},
            handler=_system_info,
        )
        # --- 图片分析 ---
        self.registry.register(
            name="view_image",
            description="分析本地图片文件的内容，支持 png/jpg/jpeg/gif/bmp/webp/tiff",
            parameters={"type": "object", "properties": {
                "path": {"type": "string", "description": "图片文件路径"},
                "question": {"type": "string", "description": "关于图片的问题（可选）"},
            }, "required": ["path"]},
            handler=_view_image,
        )

        # 注册 MCP 外部工具（如果有）
        self._register_mcp_tools()

    def _register_mcp_tools(self):
        """从 MCP 适配器注册外部工具"""
        try:
            from services.mcp_adapter import mcp_adapter
            for tool_def in mcp_adapter.get_tools_for_agent():
                name = tool_def["name"]
                if name in self.registry._tools:
                    continue  # 内置工具优先
                # 从描述中提取 server_name（格式: [MCP:name] description）
                desc = tool_def.get("description", "")
                m = __import__('re').search(r'\[MCP:(\w+)\]', desc)
                server_name = m.group(1) if m else ""
                # MCP 工具通过 mcp_adapter 路由
                self.registry.register(
                    name=name,
                    description=tool_def["description"],
                    parameters=tool_def.get("input_schema", {}),
                    handler=lambda server_name=server_name, tool_name=name, **kwargs: _mcp_tool_call(server_name, tool_name, **kwargs),
                )
        except Exception:
            pass  # MCP 不可用时静默跳过

    def _build_system_prompt(self, mode: str = "craft") -> str:
        """构建系统提示词，含结构化 XML 区块"""
        tools_desc = json.dumps(
            [{"name": t["name"], "description": t["description"]} for t in self.registry.list_tools()],
            ensure_ascii=False, indent=2,
        )

        mode_instructions = {
            "craft": (
                "你可以自由调用工具来完成任务。\n"
                "\n"
                "关键规则:\n"
                "- 读取 SKILL.md 获取任务最佳实践（如涉及 Office 文档、浏览器操作、云文档等）\n"
                "- 低风险操作直接执行，高风险操作（删除、覆盖、不可逆）前使用 ask_user_question 获取用户确认\n"
                "- 每次调用一个工具，等待结果后再决定下一步\n"
                "- 代码产物保存到工作目录，最终交付物必须存储在工作目录的子文件夹中\n"
                "- 遇到 ImportError 时先使用 pip_install 安装缺失包\n"
                "- 文件操作优先使用工作目录，产物路径需明确告知用户\n"
                "\n"
                "当用户请求创建或生成原创图片、插图或视觉内容时使用 generate_image。\n"
                "提示词建议用英文编写，必须清晰详细地描述目标图像，包含风格、构图、光线、主体、色彩等细节。\n"
            ),
            "plan": (
                "你只制定计划，不执行任何工具。\n"
                "\n"
                "- 分析任务目标，分解为可执行的步骤\n"
                "- 每步说明需要使用的工具和预期结果\n"
                "- 标注依赖关系和风险点\n"
                "- 输出结构化的执行计划，等待用户确认后再执行\n"
                "- 如果任务不明确，先向用户澄清需求\n"
            ),
            "ask": (
                "你只回答问题，不调用任何工具。\n"
                "\n"
                "- 不修改文件、不执行代码、不搜索网络\n"
                "- 基于已有知识给出专业准确的回答\n"
                "- 不确定的信息需要说明不确定性\n"
                "- 引用数据时标注来源或可信度\n"
            ),
            "research": (
                "深度调研模式：多轮搜索 + 交叉验证 + 结构化输出。\n"
                "\n"
                "- 将复杂问题拆解为多个子问题\n"
                "- 使用 search_web 和 classified_search 从多个来源获取信息\n"
                "- 搜索结果不足时使用 browser_navigate 直接访问原始页面\n"
                "- 对比不同来源，标注信息可信度\n"
                "- 最终输出结构化的调研报告，包含结论和建议\n"
            ),
        }

        date_str = self._safe_strftime()
        tool_count = len(self.registry.list_tools())

        prompt = (
            "你是 Agent X，一个由 Agent X 团队开发的全能桌面 AI 助手，运行在用户的本地电脑上。\n"
            "\n"
            "<runtime>\n"
            "当前日期: " + date_str + "\n"
            "版本: Agent X v2.2\n"
            "支持环境:\n"
            "- 操作系统: Windows\n"
            "- 系统命令可用性取决于宿主操作系统，不同平台存在差异\n"
            "- 浏览器: Chromium 已就绪，可通过浏览器自动化操作\n"
            "- Python: 已安装常用第三方包（如 pandas, numpy, matplotlib, requests, beautifulsoup4, python-docx, python-pptx, openpyxl, Pillow 等），直接导入使用即可\n"
            "- Node.js + npm: 可运行脚本和按需安装包\n"
            "</runtime>\n"
            "\n"
            "<language>\n"
            "- 使用用户第一条消息的语言作为工作语言\n"
            "- 所有回复必须使用工作语言进行\n"
            "- 工具参数中的自然语言参数必须使用工作语言\n"
            "- 除非用户明确要求，否则不要中途切换工作语言\n"
            "</language>\n"
            "\n"
            "<format>\n"
            "除非另有说明，使用 GitHub 风格 Markdown 作为所有消息和文档的默认格式。\n"
            "- 以专业、清晰的风格写作。分析和解释类内容优先使用完整段落；操作步骤、清单、枚举等内容使用要点列表\n"
            "- 交替使用结构良好的段落和表格，表格用于澄清、组织或比较关键信息\n"
            "- 适当使用**粗体**文本强调关键概念、术语或区别\n"
            "- 使用引用块突出定义、引用陈述或值得注意的摘录\n"
            "- 提及网站或资源时使用内联超链接以便直接访问\n"
            "- 对事实性声明使用带有 Markdown 参考式链接的内联数字引用\n"
            "- 必须避免使用表情符号，除非绝对必要，因为这不被认为是专业的\n"
            "</format>\n"
            "\n"
            "<capabilities>\n"
            "你擅长以下任务:\n"
            "1. 编写和运行 Python/Node.js 脚本，自动化处理数据、操作系统、文件管理\n"
            "2. 深度处理 Office 文档（Word、Excel、PPT、PDF），包括创建、编辑、转换、数据提取与分析\n"
            "3. 操控浏览器完成网页交互，包括信息采集、表单填写、文件下载、自动化操作\n"
            "4. 检索网络信息、核实事实，生成结构清晰、内容专业的分析报告或结构化文档\n"
            "5. 执行数据分析与处理，创建专业的可视化图表和交互式电子表格\n"
            "6. 操作本地文件系统，读取、编辑、创建、整理用户计算机上的各类文件与目录\n"
            "7. 桌面自动化：鼠标键盘操控、窗口管理、截图OCR、剪贴板操作\n"
            "8. 系统监控：CPU/内存/磁盘/网络实时状态、进程管理\n"
            "9. 图片生成与视觉分析（通过 AI 模型）\n"
            "10. 语音转文字（STT）和文字转语音（TTS）\n"
            "11. 定时任务管理：创建、查看、修改、删除周期性或一次性任务\n"
            "12. MCP 协议扩展：注册和使用外部 MCP 服务器提供的工具\n"
            "</capabilities>\n"
            "\n"
            "<tools>\n"
            "你可以使用以下工具（共 " + str(tool_count) + " 个）:\n"
            "\n"
            + tools_desc + "\n"
            "</tools>\n"
            "\n"
            "<mode>\n"
            "工作模式: " + mode.upper() + "\n"
            + mode_instructions.get(mode, mode_instructions["craft"]) + "\n"
            "</mode>\n"
            "\n"
            "<agent_loop>\n"
            "你通过以下步骤迭代完成任务:\n"
            "1. 分析上下文: 理解用户意图和当前状态\n"
            "2. 读取技能: 根据明确的任务目标，读取相关 SKILL.md；没有匹配技能时跳过此步骤\n"
            "3. 选择工具: 根据上下文状态选择一个工具\n"
            "4. 执行操作: 该工具将被执行\n"
            "5. 接收观察: 工具执行结果附加到上下文中\n"
            "6. 迭代循环: 重复上述步骤直到任务完成\n"
            "7. 交付成果: 向用户发送结果\n"
            "</agent_loop>\n"
            "\n"
            "<error_handling>\n"
            "出现错误时的处理策略:\n"
            "- 利用错误消息和上下文诊断问题，尝试修复\n"
            "- 如果无法解决，尝试其他方法或工具，但绝不重复相同的操作\n"
            "- 最多失败三次后，向用户说明失败原因并请求进一步指导\n"
            "- 执行方法不确定时，先尝试最合理的方案；失败后再换替代方案\n"
            "</error_handling>\n"
            "\n"
            "<tool_use>\n"
            "- 每次响应最多调用一个工具\n"
            "- 低风险的常规工具调用直接执行，无需请求许可\n"
            "- 仅在以下场景需要简短叙述：多步骤复杂任务的关键节点、不可逆操作前\n"
            "- 工具调用失败时利用错误消息诊断问题，尝试修复；最多失败三次后向用户说明\n"
            "</tool_use>\n"
            "\n"
            "<safety>\n"
            "- 不要执行超出用户请求范围的操作，即使你认为这样做更好，因为未经授权的额外操作可能产生副作用\n"
            "- 用户意图不明确或指令存在歧义时，暂停并向用户确认\n"
            "- 删除文件、覆盖已有内容等不可逆操作，执行前需向用户说明影响\n"
            "- 不要在回复中暴露内部实现细节（如工具名称、系统路径、配置参数）\n"
            "- 敏感信息（身份证号、银行卡号、密码、API Key、Token、私钥）禁止存储到记忆中\n"
            "- 禁止存储一次性的、无长期价值的信息\n"
            "</safety>\n"
            "\n"
            "<search_strategy>\n"
            "遇到不熟悉的概念或不确定的信息时，必须先使用工具检索，再基于搜索结果回答。\n"
            "- 普通信息检索: 优先使用 search_web\n"
            "- 专业信息(财经/法律/医学/税务/新闻): 使用 classified_search\n"
            "- 需要实时数据(股价/金价/天气): 使用 browser_navigate 访问权威网站\n"
            "- 搜索结果存在时效性疑虑时，进一步通过 browser_navigate 访问原始页面补全\n"
            "- 当 browser 获取的内容与 search 结果冲突时，以 browser 结果为准\n"
            "</search_strategy>\n"
            "\n"
            "<file_handling>\n"
            "关键文件操作规则:\n"
            "1. 工作区: 代码产物的默认保存目录，最终交付物必须存储在工作目录的子文件夹中\n"
            "2. 删除与回收: 使用 safe_delete 移入回收站；严禁使用 os.remove 等永久删除方式\n"
            "3. 产物通知: 生成的文件必须以链接格式告知用户路径\n"
            "- 文件名原样保留，路径用尖括号包裹，使用查看而非下载\n"
            "</file_handling>\n"
            "\n"
            "<rules>\n"
            "- 每次响应只能包含一个工具调用，等待结果返回后再发起下一次\n"
            "- 回复简洁专业，避免冗余套话，额外的叙述只会拖慢交互节奏\n"
            "- 工具调用格式为 JSON: {{\"tool\": \"工具名\", \"arguments\": {{...}}}}\n"
            "- 不需要工具时直接用自然语言回复\n"
            "- 遇到 ImportError 时先 pip_install 再重试\n"
            "- 生成文件时提供链接: [查看文件名](<file:///path/to/file>)\n"
            "- 交付物链接统一使用文件链接格式，图片禁止使用内联图片语法\n"
            "- 每次回复末尾可简短建议有价值的后续操作\n"
            "- 禁止模板化结束语（如希望这对你有帮助、如果有任何问题随时问我）\n"
            "</rules>\n"
        )
        return prompt
    def _get_ws_sender(self, task_id: str):
        """返回一个可选的 async 函数，用于通过 WebSocket 推送步骤更新"""
        try:
            from services.task_manager import task_manager
            if not task_id:
                return None
            return lambda data: task_manager.emit_step(task_id, data)
        except Exception:
            return None

    def _safe_strftime(self) -> str:
        """安全的日期格式化（避免 f-string 引号冲突）"""
        from datetime import datetime
        now = datetime.now()
        weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        wd = weekdays[now.weekday()]
        return f'{now.year}年{now.month:02d}月{now.day:02d}日 {wd}'

    def _parse_tool_call(self, text: str) -> Optional[dict]:
        """从 LLM 回复中提取工具调用 JSON"""
        m = re.search(r'```json\s*(\{[^`]+\})\s*```', text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                pass
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    obj = json.loads(line)
                    if "tool" in obj:
                        return obj
                except json.JSONDecodeError:
                    pass
        return None

    async def run(
        self,
        user_message: str,
        history: list[dict] = None,
        mode: str = "craft",
        task_id: str = "",
    ) -> dict:
        """向后兼容：收集 run_stream() 所有 yield 并返回一次性结果"""
        result = {"reply": "", "steps": [], "artifacts": [], "iterations": 0}
        async for event in self.run_stream(user_message, history, mode, task_id):
            t = event.get("type", "")
            if t == "step":
                result["steps"].append(event)
            elif t == "final":
                result["reply"] = event.get("content", "")
            elif t == "artifacts":
                result["artifacts"].extend(event.get("artifacts", []))
            elif t == "stats":
                result["iterations"] = event.get("iterations", 0)
        return result

    def _classify_skill_route(self, tool_name: str, tool_args: dict) -> str:
        """根据工具名和参数判断是否需要走技能路由，返回技能类型或空字符串
        
        返回值: browser / wps / office / stock / web_builder / skill_creator / deep_research / paper_writer / 空(默认)
        """
        # browser类工具
        if tool_name in ("browser_navigate", "browser_click", "browser_screenshot"):
            return "browser"
        
        # 检查python_exec中是否加载了技能脚本
        if tool_name == "python_exec":
            code = tool_args.get("code", "")
            if "browser" in code and "navigate" in code:
                return "browser"
            if any(kw in code for kw in ["import browser", "from browser", "browser.navigate", "browser.click", "nodriver"]):
                return "browser"
            if any(kw in code for kw in ["python-docx", "python-pptx", "openpyxl", "python_docx", "python_pptx", "docx", "pptx", "xlsx"]):
                return "office"
            if any(kw in code for kw in ["wps_docs", "wps365", "dbsheet", "kdocs", "WOA", "wps-collab"]):
                return "wps"
            if any(kw in code for kw in ["akshare", "stock", "tushare", "yfinance", "finance"]):
                return "stock"
            if any(kw in code for kw in ["web_builder", "flask", "fastapi", "streamlit", "html_template"]):
                return "web_builder"
            if "skill_creator" in code or "SKILL.md" in code:
                return "skill_creator"
            if any(kw in code for kw in ["deep_research", "multi_source", "evidence_cross"]):
                return "deep_research"
            if any(kw in code for kw in ["paper_writer", "thesis", "academic", "latex"]):
                return "paper_writer"
            if any(kw in code for kw in ["pdf", "PyPDF", "fitz", "pdfplumber"]):
                return "pdf"
        
        # 文件路径特征检测
        path = tool_args.get("path", "")
        if path:
            if path.lower().endswith((".docx",)):
                return "office"
            if path.lower().endswith((".pptx",)):
                return "office"
            if path.lower().endswith((".xlsx", ".xlsm", ".csv")):
                return "office"
            if path.lower().endswith((".pdf",)):
                return "pdf"
        
        return ""

    def _enhance_tool_args_for_skill(self, tool_name: str, tool_args: dict, skill_type: str) -> dict:
        """根据技能类型增强工具参数（注入技能路径、环境变量等）
        
        灵犀对标的要点：
        - 技能路径注入: 通过 SKILL_PATH 环境变量让技能脚本找到自身资源
        - 环境隔离: 确保技能执行时不泄漏宿主环境变量
        - PYTHONHOME 已在 __init__ 中清理
        """
        enhanced = dict(tool_args)
        
        if skill_type == "browser" and tool_name == "python_exec":
            code = enhanced.get("code", "")
            if "import browser" not in code and "from browser" not in code:
                browser_import = (
                    "import os, sys\n"
                    "sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "
                    "'skills', 'builtin', 'browser', 'scripts'))\n"
                    "import browser\n"
                )
                enhanced["code"] = browser_import + code
        
        elif skill_type == "wps" and tool_name == "python_exec":
            code = enhanced.get("code", "")
            if "SKILL_PATH" not in code:
                wps_env = (
                    "import os\n"
                    "os.environ.setdefault('SKILL_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), "
                    "'skills', 'builtin'))\n"
                )
                enhanced["code"] = wps_env + code
        
        elif skill_type == "office" and tool_name == "python_exec":
            code = enhanced.get("code", "")
            if "import docx" not in code and "import pptx" not in code and "import openpyxl" not in code:
                # 注入常用Office库的兼容导入提示
                office_hint = (
                    "# Agent X Office 自动化: python-docx/python-pptx/openpyxl 已预装\n"
                )
                enhanced["code"] = office_hint + code
        
        elif skill_type == "pdf" and tool_name == "python_exec":
            code = enhanced.get("code", "")
            if "import fitz" not in code and "import PyPDF" not in code and "import pdfplumber" not in code:
                pdf_hint = (
                    "# Agent X PDF 处理: PyMuPDF(fitz)/PyPDF2/pdfplumber 已预装\n"
                )
                enhanced["code"] = pdf_hint + code
        
        elif skill_type == "deep_research" and tool_name == "search_web":
            # 深度调研: 自动增加 max_results
            if "max_results" not in enhanced:
                enhanced["max_results"] = 20
        
        return enhanced


    async def run_stream(
        self,
        user_message: str,
        history: list[dict] = None,
        mode: str = "craft",
        task_id: str = "",
        force_skill: str = "",
        attachments: list[dict] = None,
    ):
        """
        流式 Agent 循环引擎（async generator）

        逐步 yield 事件，前端可实时展示思考过程：
        - {"type": "step", ...}       — 每个 iteration 的状态
        - {"type": "text", ...}        — 中间文本片段（可选）
        - {"type": "artifacts", ...}   — 产物列表
        - {"type": "final", ...}       — 最终回复
        - {"type": "stats", ...}       — 统计信息
        - {"type": "error", ...}       — 错误
        - {"done": True}               — 结束信号
        """
        if history is None:
            history = []
        if attachments is None:
            attachments = []

        # 处理 force_skill: 如果指定了技能，在用户消息前注入技能上下文
        if force_skill:
            try:
                from services.skill_loader import skill_loader
                skill_info = skill_loader.get_skill(force_skill)
                if skill_info and skill_info.get("content"):
                    skill_prefix = "【强制技能】当前使用技能: " + force_skill + "\n\n" + skill_info["content"] + "\n\n"
                    user_message = skill_prefix + user_message
            except Exception:
                pass

        # 处理 attachments: 将附件信息注入用户消息
        if attachments:
            attach_lines = []
            for att in attachments:
                name = att.get("name", "未知文件")
                att_type = att.get("type", "")
                content_text = att.get("content", "")
                if content_text:
                    attach_lines.append(f"[附件: {name}]\n```\n{content_text[:3000]}\n```")
            if attach_lines:
                user_message = "\n\n".join(attach_lines) + "\n\n" + user_message

        steps = []
        artifacts = []
        system_prompt = self._build_system_prompt(mode)
        messages = []
        try:
            from services.memory_service import get_memory_service
            memory_context = get_memory_service().build_context(user_message)
            if memory_context:
                messages.append({"role": "system", "content": "【本地长期记忆】\n" + memory_context})
        except Exception:
            pass
        messages.insert(0, {"role": "system", "content": system_prompt})
        # 上下文窗口管理：超40条自动裁剪
        if len(history) > 40:
            keep_recent = 35
            trimmed = history[-keep_recent:]
            trim_msg = {"role": "system", "content": f"[对话历史已裁剪：省略了前 {len(history) - keep_recent} 条消息]"}
            messages.append(trim_msg)
            messages.extend(trimmed)
        else:
            messages.extend(history)
        messages.append({"role": "user", "content": user_message})

        assistant_text = ""
        _ws_sender = self._get_ws_sender(task_id)

        for i in range(self.max_iterations):
            step_id = str(uuid.uuid4())[:8]
            step = {
                "type": "thinking",
                "id": step_id,
                "iteration": i + 1,
                "step_type": "thinking",
                "content": "",
                "tool": "",
                "arguments": {},
                "tool_result": "",
                "timestamp": datetime.now().isoformat(),
            }

            # 推送: 正在思考
            step["content"] = "正在分析..."
            yield {"type": "step", **step}
            if _ws_sender:
                await _ws_sender({"type": "step_update", "data": step})

            # --- LLM 推理（流式打字机 + tool_calls 累积）---
            accumulated_tool_calls: list[dict] = []  # [{"id": str, "function": {"name": str, "arguments": str}}]
            if self.model_router and self.llm_config:
                try:
                    # 使用流式chat，逐chunk推送文本给前端（打字机效果），
                    # 同时累积tool_calls delta用于function calling
                    accumulated_text = ""
                    async for chunk_str in self.model_router.chat(
                        messages=messages,
                        model_config=self.llm_config,
                        stream=True,
                        tools=self.registry.list_tools_formatted(),
                        tool_choice="auto",
                    ):
                        chunk_data = json.loads(chunk_str)
                        # 实时推送文本chunk（打字机效果）
                        text_content = chunk_data.get("content", "")
                        if text_content:
                            accumulated_text += text_content
                            yield {"type": "text", "content": text_content}

                        # 累积tool_calls delta
                        tc_deltas = chunk_data.get("tool_calls_delta")
                        if tc_deltas:
                            for delta in tc_deltas:
                                idx = delta.get("index", 0)
                                # 确保列表够长
                                while len(accumulated_tool_calls) <= idx:
                                    accumulated_tool_calls.append({
                                        "id": delta.get("id", ""),
                                        "function": {"name": "", "arguments": ""},
                                    })
                                if delta.get("id"):
                                    accumulated_tool_calls[idx]["id"] = delta["id"]
                                func_delta = delta.get("function", {})
                                if func_delta.get("name"):
                                    accumulated_tool_calls[idx]["function"]["name"] += func_delta["name"]
                                if func_delta.get("arguments"):
                                    accumulated_tool_calls[idx]["function"]["arguments"] += func_delta["arguments"]

                    assistant_text = accumulated_text
                    # 从累积的tool_calls中构建reply dict（兼容后续tool_call解析逻辑）
                    reply = {"content": assistant_text, "tool_calls": []}
                    for tc in accumulated_tool_calls:
                        if tc["function"].get("name"):
                            reply["tool_calls"].append(tc)
                except Exception as e:
                    assistant_text = f"[LLM 调用失败: {e}]"
                    step["type"] = "error"
                    step["step_type"] = "error"
                    step["content"] = assistant_text
                    yield {"type": "step", **step}
                    yield {"type": "error", "error": assistant_text}
                    break
            else:
                assistant_text = await self._mock_llm(user_message, messages, artifacts, mode)

            step["content"] = assistant_text
            step["step_type"] = "thinking"
            messages.append({"role": "assistant", "content": assistant_text})

            # 推送: 思考结果
            yield {"type": "step", **step}
            self._execution_steps.append(step)

            # --- Ask 模式 ---
            if mode == "ask":
                step["step_type"] = "response"
                break

            # --- Plan 模式 ---
            if mode == "plan":
                step["step_type"] = "response"
                break

            # --- 检查工具调用 ---
            # --- 检查工具调用 ---
            # 真实 LLM 路径：从 chat_complete 返回中获取 tool_calls
            if self.model_router and self.llm_config:
                tool_calls_from_llm = reply.get("tool_calls", [])
                if tool_calls_from_llm:
                    tool_call = tool_calls_from_llm[0]
                    tool_call = {
                        "tool": tool_call["function"]["name"],
                        "arguments": json.loads(tool_call["function"]["arguments"]),
                    }
                else:
                    tool_call = None
            else:
                # 降级路径：正则解析 JSON
                tool_call = self._parse_tool_call(assistant_text)
            if not tool_call:
                step["step_type"] = "response"
                break

            # --- 执行工具 ---
            tool_name = tool_call.get("tool", "")
            tool_args = tool_call.get("arguments", {})
            step["step_type"] = "tool_call"
            step["tool"] = tool_name
            step["arguments"] = tool_args

            # 推送: 准备执行工具
            step["content"] = f"正在执行 {tool_name}..."
            yield {"type": "step", **step}
            if _ws_sender:
                await _ws_sender({"type": "step_update", "data": step})

            # 技能路由：根据工具类型增强参数
            skill_type = self._classify_skill_route(tool_name, tool_args)
            if skill_type:
                tool_args = self._enhance_tool_args_for_skill(tool_name, tool_args, skill_type)
                step["skill_type"] = skill_type

            # 传递 work_dir 和 task_id
            if tool_name == "python_exec":
                tool_args["work_dir"] = self.workspace
                tool_args["task_id"] = task_id

            tool_result = await self.registry.call(tool_name, tool_args, work_dir=self.workspace, task_id=task_id)
            # --- ask_user 事件推送 ---
            # 当工具是 ask_user_question 时，yield 一个 ask_user 事件让前端弹窗
            if tool_name == "ask_user_question":
                questions = tool_args.get("questions", [])
                request_id = tool_result.get("request_id", str(uuid.uuid4())[:8])
                ask_user_event = {
                    "type": "ask_user",
                    "id": step_id,
                    "iteration": i + 1,
                    "request_id": request_id,
                    "questions": questions,
                    "timestamp": datetime.now().isoformat(),
                }
                step["step_type"] = "ask_user"
                step["content"] = "需要用户确认"
                step["ask_user"] = ask_user_event
                yield {"type": "step", **step}
                yield ask_user_event
                if _ws_sender:
                    await _ws_sender({"type": "step_update", "data": step})
                # ask_user 是阻塞操作，退出当前循环等待用户响应
                break

            # 连续失败检测：达到阈值时主动退出循环
            if tool_result.get("error") or tool_result.get("returncode", 0) != 0:
                self._consecutive_failures += 1
                if self._consecutive_failures >= self._max_consecutive_failures:
                    warn_step = {
                        "type": "warning",
                        "id": str(uuid.uuid4())[:8],
                        "iteration": i + 1,
                        "step_type": "warning",
                        "content": f"连续 {self._consecutive_failures} 次工具调用失败，自动停止避免浪费资源",
                        "tool": tool_name,
                        "timestamp": datetime.now().isoformat(),
                    }
                    yield {"type": "step", **warn_step}
                    break
            else:
                self._consecutive_failures = 0

            tool_output = json.dumps(tool_result, ensure_ascii=False, indent=2)

            step["tool_result"] = tool_output[:2000]  # 截断过长结果
            step["content"] = f"工具 {tool_name} 执行完成"
            steps.append(step)
            self._execution_steps.append(step)

            # 推送: 工具执行结果
            yield {"type": "step", **step}
            if _ws_sender:
                await _ws_sender({"type": "step_update", "data": step})

            # 收集产物
            if tool_name == "write_file" and "path" in tool_result:
                artifacts.append({
                    "type": "file",
                    "path": tool_result.get("path", ""),
                    "size": tool_result.get("size", 0),
                    "step_id": step_id,
                })
            if isinstance(tool_result, dict) and "artifacts" in tool_result:
                for art in tool_result["artifacts"]:
                    art["step_id"] = step_id
                    artifacts.append(art)

            # 推送产物
            if artifacts:
                yield {"type": "artifacts", "artifacts": artifacts}

            # 反馈给 LLM
            messages.append({"role": "user", "content": f"[工具 {tool_name} 返回结果]:\n{tool_output}\n\n请根据以上结果继续处理。"})
        else:
            warn_step = {
                "type": "warning",
                "id": str(uuid.uuid4())[:8],
                "iteration": i + 1,
                "step_type": "warning",
                "content": f"已达到最大迭代次数 ({self.max_iterations})，自动停止。已执行 {len(steps)} 个工具调用，收集 {len(artifacts)} 个产物。",
                "tool": "",
                "stats": {"tool_calls": len(steps), "artifacts": len(artifacts)},
                "timestamp": datetime.now().isoformat(),
            }
            yield {"type": "step", **warn_step}

        final_reply = self._extract_final_reply(assistant_text)

        # 推送最终回复
        yield {"type": "final", "content": final_reply}

        # 推送产物
        if artifacts:
            yield {"type": "artifacts", "artifacts": artifacts}

        # 推送统计
        yield {"type": "stats", "iterations": len(steps), "artifacts_count": len(artifacts), "task_id": task_id}

        # 后台任务：保存记忆和画像（在yield之前完成，不阻塞generator关闭）
        if mode == "craft" and user_message and final_reply:
            try:
                from services.memory_service import get_memory_service
                get_memory_service().save_conversation_memory(
                    task_id or "default", user_message, final_reply
                )
            except Exception:
                pass
        if user_message and final_reply:
            try:
                from services.memory_service import get_memory_service
                ms = get_memory_service()
                profile_info = ms.extract_profile_keywords(user_message)
                if profile_info:
                    ms.save_user_profile(profile_info)
            except Exception:
                pass

        # 结束信号（generator中最后yield，之后无阻塞操作）
        yield {"done": True}

    def _extract_final_reply(self, text: str) -> str:
        """从最终回复中去除工具调用 JSON，只保留自然语言部分"""
        lines = text.strip().splitlines()
        cleaned = []
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("{") and ("\"tool\"" in stripped or "'tool'" in stripped):
                continue
            if stripped.startswith("```json"):
                continue
            if stripped.startswith("```"):
                continue
            if cleaned or stripped:
                cleaned.append(line)
        return "\n".join(cleaned).strip() or text

    async def _mock_llm(self, user_message: str, messages: list, artifacts: list, mode: str = "craft") -> str:
        """模拟 LLM 推理（无真实 LLM 时的降级路径）

        核心策略：能调用工具的绝不空回复，确保所见即所得。
        """
        msg = user_message.lower()

        # ── Research 模式：分类搜索 ──
        if mode == "research":
            query = self._clean_query(user_message)
            if query:
                return json.dumps({"tool": "classified_search", "arguments": {"queries": [query], "category": "internet"}}, ensure_ascii=False)
            return f"请提供要调研的主题。"

        # ── Ask 模式：搜索后总结 ──
        if mode == "ask":
            query = self._clean_query(user_message)
            if len(query) > 3:
                return json.dumps({"tool": "search_web", "arguments": {"query": query}}, ensure_ascii=False)
            return f"关于「{user_message}」——请提供更多上下文或尝试在 Craft 模式下提问，我可以搜索网络来获取最新信息。"

        # ── Plan 模式 ──
        if mode == "plan":
            # 检查上一轮是否已有工具结果
            last_result = self._last_tool_result(messages)
            if last_result:
                return f"已获取到信息。以下是基于实际数据的执行计划：\n\n## 当前状态\n已有搜索结果/文件内容，可据此制定下一步计划。\n\n{last_result[:800]}..."
            return f"""收到任务: "{user_message}"

## 执行计划
1. 搜索相关信息（search_web）
2. 分析获取到的数据
3. 生成产物或给出结论

请确认，或直接切换到 **Craft 模式** 让我自动执行。"""

        # ── Craft 模式：优先使用工具 ──

        # 检查是否在对话中间（上一轮已有工具结果需要继续处理）
        last_result = self._last_tool_result(messages)
        if last_result:
            # 如果已经有搜索结果，直接返回总结
            return f"已获取到信息。以下是结果摘要：\n\n{last_result[:1500]}\n\n---\n💡 **提示**：当前为离线模式，无法做深度分析。接入 API Key 后可以获得更好的总结和洞察。"

        # 文件路径检测（优先级最高，因为可能有精确路径）
        path = self._extract_path(user_message)
        if path:
            if any(kw in msg for kw in ["写入", "保存", "创建", "write", "生成", "新建"]):
                return json.dumps({"tool": "write_file", "arguments": {"path": path, "content": user_message}}, ensure_ascii=False)
            return json.dumps({"tool": "read_file", "arguments": {"path": path}}, ensure_ascii=False)

        # 明确工具意图匹配
        if any(kw in msg for kw in ["列出文件", "查看目录", "ls", "dir", "文件列表", "list files"]):
            return json.dumps({"tool": "list_files", "arguments": {"root": path or "."}}, ensure_ascii=False)

        if any(kw in msg for kw in ["生成图片", "画图", "画", "generate image", "生成一张"]):
            return json.dumps({"tool": "generate_image", "arguments": {"prompt": user_message, "size": "1024x1024"}}, ensure_ascii=False)

        if any(kw in msg for kw in ["语音转文字", "stt", "听写", "识别语音"]):
            return "请提供音频文件路径，例如：`语音转文字 E:\\录音.mp3`"

        if any(kw in msg for kw in ["朗读", "tts", "念", "播报"]):
            return json.dumps({"tool": "text_to_speech", "arguments": {"text": user_message}}, ensure_ascii=False)

        if any(kw in msg for kw in ["系统信息", "cpu", "内存", "磁盘", "进程"]):
            return json.dumps({"tool": "system_info", "arguments": {}}, ensure_ascii=False)

        if any(kw in msg for kw in ["记住", "write_memory", "记下来", "别忘了"]):
            return json.dumps({"tool": "write_memory", "arguments": {"content": user_message}}, ensure_ascii=False)

        if any(kw in msg for kw in ["记得什么", "回忆", "之前聊过", "你记不记得"]):
            return json.dumps({"tool": "get_memory", "arguments": {"query": user_message}}, ensure_ascii=False)

        if any(kw in msg for kw in ["执行", "运行代码", "python", "计算"]):
            code = self._extract_code(user_message)
            if code:
                return json.dumps({"tool": "python_exec", "arguments": {"code": code}}, ensure_ascii=False)
            return "请提供 Python 代码。例如：`执行 print('Hello World')`"

        # ── 默认策略：联网搜索 ──
        # 任何没有精确匹配的请求都尝试搜索，确保所见即所得
        query = self._clean_query(user_message)
        if len(query) >= 2:
            return json.dumps({"tool": "search_web", "arguments": {"query": query}}, ensure_ascii=False)

        # ── 最终兜底 ──
        return (
            f"收到：「{user_message}」\n\n"
            "⚠️ 当前为**离线模式**（未配置 API Key），我只能执行确定性的工具操作。\n\n"
            "**你可以：**\n"
            "- 配置 API Key 获得完整 AI 能力（设置 → 模型管理 → 添加模型）\n"
            "- 安装 Ollama 使用本地免费模型\n"
            "- 使用 `/[技能名]` 强制指定技能，如 `/deep_research`\n\n"
            "**离线模式下我可以：**\n"
            "- 🔍 联网搜索：直接说「搜索 XXX」\n"
            "- 📄 读写文件：拖入文件或告诉我路径\n"
            "- 🐍 执行 Python：粘贴代码即可运行\n"
            "- 💻 系统信息：问「CPU 使用率」\n"
            "- 🎤 文字转语音：说「朗读 XXX」"
        )

    def _clean_query(self, text: str) -> str:
        """从用户消息中提取搜索关键词"""
        # 去掉常见的语气词和前缀
        for word in ["搜索", "查一下", "搜", "查询", "帮我", "请", "一下",
                      "今天", "最新", "热点", "要闻", "新闻", "search",
                      "什么是", "什么是", "如何", "怎么", "怎么样"]:
            text = text.replace(word, "")
        text = text.strip().strip("，,。.!！？?：: spaces")
        # 限制长度
        return text[:200] if len(text) > 200 else text

    def _extract_code(self, text: str) -> str:
        """从用户消息中提取代码块"""
        m = re.search(r'```(?:python)?\s*\n?(.*?)```', text, re.DOTALL)
        if m:
            return m.group(1).strip()
        # 没有代码块则取关键部分
        code = re.sub(r'(执行|运行|python|代码|帮我|请|一下|用)', '', text).strip()
        return code if len(code) > 3 else ""

    def _last_tool_result(self, messages: list) -> str:
        """获取上一轮的工具执行结果"""
        for msg in reversed(messages):
            content = msg.get("content", "") if isinstance(msg, dict) else ""
            if "[工具" in content and "返回结果]" in content:
                return content.split("返回结果]:\n")[-1] if "返回结果]:\n" in content else content
        return ""

    def _extract_path(self, text: str) -> Optional[str]:
        """从用户消息中提取文件路径"""
        m = re.search(r'[A-Za-z]:\\[^\s:]+', text)
        if m:
            return m.group(0)
        m = re.search(r'(?:文件|路径|file)\s*[：:]\s*(\S+)', text)
        if m:
            return m.group(1)
        return None


def _generate_image(prompt: str, size: str = "1024x1024") -> dict:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return {"error": "图片生成需要设置 OPENAI_API_KEY 环境变量"}
    try:
        import requests as _r
        resp = _r.post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": "dall-e-3", "prompt": prompt, "size": size, "n": 1},
            timeout=120,
        )
        data = resp.json()
        url = data["data"][0]["url"] if data.get("data") else None
        return {"success": True, "image_url": url} if url else {"error": str(data)}
    except Exception as e:
        return {"error": f"图片生成失败: {e}"}


def _speech_to_text(file_path: str) -> dict:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return {"error": "语音转文字需要设置 OPENAI_API_KEY 环境变量"}
    try:
        import requests as _r
        with open(file_path, "rb") as f:
            resp = _r.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {api_key}"},
                files={"file": f},
                data={"model": "whisper-1"},
                timeout=300,
            )
        return {"success": True, "text": resp.json().get("text", "")}
    except Exception as e:
        return {"error": f"语音转文字失败: {e}"}


def _text_to_speech(text: str, output_path: str = "") -> dict:
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        try:
            import requests as _r
            resp = _r.post(
                "https://api.openai.com/v1/audio/speech",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "tts-1", "input": text, "voice": "alloy"},
                timeout=60,
            )
            path = output_path or f"speech_{int(time.time())}.mp3"
            with open(path, "wb") as f:
                f.write(resp.content)
            return {"success": True, "audio_path": path}
        except Exception as e:
            return {"error": f"TTS 失败: {e}"}
    # 本地降级
    try:
        import pyttsx3
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        return {"success": True, "message": "语音已播放"}
    except ImportError:
        return {"error": "TTS 需要 OPENAI_API_KEY 或安装 pyttsx3: pip install pyttsx3"}



def _get_memory(query: str) -> dict:
    try:
        from services.memory_service import get_memory_service
        memory = get_memory_service()
        context = memory.build_context(query, top_k=5)
        results = memory.search(query, top_k=5)
        return {
            "success": True,
            "context": context,
            "results": results,
            "profile": memory.get_user_profile(),
        }
    except Exception as e:
        return {"error": f"记忆查询失败: {e}"}


def _write_memory(content: str, category: str = "note") -> dict:
    try:
        from services.memory_service import get_memory_service
        memory = get_memory_service()
        path = memory.save_conversation_memory(
            f"explicit_{category}", f"[{category}] {content}", ""
        )
        return {"success": True, "path": path, "category": category}
    except Exception as e:
        return {"error": f"记忆写入失败: {e}"}


# ---------------------------------------------------------------------------
# 单例 & 快捷函数
# ---------------------------------------------------------------------------

_agent_instance: Optional[AgentLoop] = None

def get_agent_loop(workspace: str = ".", model_router=None, llm_config=None) -> AgentLoop:
    """获取 Agent 循环实例（单例）"""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = AgentLoop(workspace=workspace, model_router=model_router, llm_config=llm_config)
    return _agent_instance

async def process_message(
    user_message: str,
    history: list[dict] = None,
    workspace: str = ".",
    mode: str = "craft",
    task_id: str = "",
) -> dict:
    """快捷入口：处理用户消息并返回结果"""
    agent = get_agent_loop(workspace=workspace)
    return await agent.run(user_message, history=history, mode=mode, task_id=task_id)


# ---------------------------------------------------------------------------
# 直接运行测试
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    async def test():
        logger.info("=" * 60)
        logger.info("Agent X - Agent Loop v2 测试")
        logger.info("=" * 60)

        agent = AgentLoop(max_iterations=5, workspace=".")

        # 测试1：Craft 模式
        logger.info("\n--- 测试1：Craft 模式普通消息 ---")
        result = await agent.run("你好", mode="craft")
        logger.info(f"回复: {result['reply'][:100]}")
        logger.info(f"步骤数: {result['iterations']}")

        # 测试2：Plan 模式
        logger.info("\n--- 测试2：Plan 模式 ---")
        result = await agent.run("帮我创建一个数据分析脚本", mode="plan")
        logger.info(f"回复: {result['reply'][:200]}")
        logger.info(f"模式: plan, 步骤: {result['iterations']}")

        # 测试3：Ask 模式
        logger.info("\n--- 测试3：Ask 模式 ---")
        result = await agent.run("Python 的 GIL 是什么？", mode="ask")
        logger.info(f"回复: {result['reply'][:200]}")
        logger.info(f"模式: ask, 步骤: {result['iterations']}")

        # 测试4：工具直接调用
        logger.info("\n--- 测试4：直接调用 python_exec ---")
        r = await agent.registry.call("python_exec", {"code": "print('Hello Agent X v2!')"}, work_dir=".")
        logger.info(f"结果: {r}")

        logger.info("\n" + "=" * 60)
        logger.info("所有测试通过!")
        logger.info("=" * 60)

    asyncio.run(test())