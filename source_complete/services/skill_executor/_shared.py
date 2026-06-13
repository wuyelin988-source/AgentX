"""
Agent X - Skill Executor v3.1
真实 LLM + 技能匹配 + 工具调用 + 代码执行
- Plan模式：LLM制定计划后等待用户确认，不执行代码
- Ask模式：纯对话，禁止代码执行
- Craft模式：全功能执行（工具调用 + Python执行 + 多轮迭代）
"""

import json
import ast
import asyncio
import re
import time
import uuid
import os
import shutil
from datetime import datetime
from typing import AsyncGenerator, Any, Optional

from services.llm import llm_router
from services.skill_loader import skill_loader
from services.sandbox import execute_code
from services.task_manager import task_manager
from services.tools import _search_web, _read_file, _write_file, _list_files, _python_exec, _get_memory, _write_memory, _generate_image, _speech_to_text, _text_to_speech
import config as _cfg

# 可用工具定义（发给 LLM 的 tool list）
_TOOLS_DEF = [
    {"name": "python_exec", "description": "执行 Python 代码，用于数据处理、文件生成（docx/xlsx/pptx/pdf）、图表绘制、网络请求等", "parameters": {"code": "Python 代码字符串"}},
    {"name": "powershell_exec", "description": "执行 Windows PowerShell 命令，用于本机桌面排障、打开系统设置、查询服务/设备/进程等", "parameters": {"command": "PowerShell 命令字符串"}},
    {"name": "write_file", "description": "将内容写入文件，创建新文件或覆盖已有文件", "parameters": {"path": "文件路径", "content": "要写入的内容"}},
    {"name": "read_file", "description": "读取文件内容", "parameters": {"path": "文件路径"}},
    {"name": "list_files", "description": "列出目录下的文件", "parameters": {"root": "目录路径"}},
    {"name": "search_web", "description": "搜索网络信息", "parameters": {"query": "搜索关键词"}},
    {"name": "browser", "description": "通过 Chrome/Edge 浏览器打开网页、抓取内容、截图", "parameters": {"url": "网页地址"}},
    {"name": "get_memory", "description": "查找本地记忆和用户画像", "parameters": {"query": "搜索关键词"}},
    {"name": "write_memory", "description": "将重要信息写入跨对话记忆", "parameters": {"content": "要记住的内容", "category": "可选: fact/preference/task/note"}},
    {"name": "generate_image", "description": "AI 生成图片（需 OPENAI_API_KEY）", "parameters": {"prompt": "图片描述", "size": "可选: 1024x1024"}},
    {"name": "speech_to_text", "description": "音频文件转文字（需 OPENAI_API_KEY）", "parameters": {"file_path": "音频文件路径"}},
    {"name": "text_to_speech", "description": "文字转语音（需 OPENAI_API_KEY）", "parameters": {"text": "要朗读的文字"}},
    {"name": "ask_user_question", "description": "需要用户确认时向用户提问（高风险操作前必须调用）", "parameters": {"questions": "问题列表，每项含question和options字段"}},
]

# Pre-compiled regex patterns (module level, one-time compilation)
# 防御性过滤：LLM输出中的冗余文件描述（对标灵犀简洁风格）
_RE_DONE_FILE_DESC = re.compile(r'(?:^|\n)\s*已完成[。.]\s*(?=\S)', re.MULTILINE)
_RE_DONE_WITH_SIZE = re.compile(r'已完成[。.][^\n]{2,60}(?:字节|[BKMGT]B)', re.DOTALL)
_RE_ACTION_WITH_SIZE = re.compile(r'(?:已(?:创建|生成|保存|导出|写入|下载|上传))[^\n]{2,80}?(?:\d[\d.]*\s*(?:字节|[KMG]?B))[^\n]*[。.]?(?:\s*(?=\n|$))', re.DOTALL)
_RE_FILE_WITH_SIZE = re.compile(r'(?:文件名?\s*[：:])[^\n]{2,80}?(?:\d[\d.]*\s*(?:字节|[KMG]?B))[^\n]*[。.]?(?:\s*(?=\n|$))', re.DOTALL)
_RE_FILENAME_DASH = re.compile(r'文件名\s+[^\n]+—[^\n]*?(?:字节|[KMG]?B)[^\n]*[。.]?(?:\s*(?=\n|$))')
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
_RE_CLEAN_TOOL_CALLS_XML = re.compile(r'<tool_calls>[\s\S]*?</tool_calls>', re.DOTALL)
_RE_FUNCTION_CALLS = re.compile(r'<function_calls>[\s\S]*?</function_calls>', re.DOTALL)

def _split_llm_for_chat(text: str) -> tuple[str, bool]:
    """分离聊天区文字与可执行块（代码/工具 JSON）。"""
    has_exec = bool(
        _RE_CODE_BLOCK.search(text)
        or _RE_TOOL_MARKER.search(text)
        or _RE_TOOL_MARKER_ALT.search(text)
        or '<function_calls>' in text
        or '<tool_calls>' in text
    )
    chat = _RE_CLEAN_CODE_BLOCK.sub("", text)
    chat = _RE_CLEAN_DSML.sub("", chat)
    chat = _RE_FUNCTION_CALLS.sub("", chat)  # DeepSeek V4 Pro function calling 格式
    chat = _RE_CLEAN_TOOL_CALLS_XML.sub("", chat)  # Anthropic/Claude tool_calls 格式
    chat = _RE_CLEAN_TOOL_JSON_DQ.sub("", chat)
    chat = _RE_CLEAN_TOOL_JSON_SQ.sub("", chat)
    chat = "\n".join(
        line for line in chat.splitlines()
        if not re.search(r"\b(the user|let me|this is a|i need to|i should|asking me)\b", line, re.I)
    )
    # 清除冗余文件描述（对标灵犀简洁风格）
    chat = _RE_DONE_WITH_SIZE.sub('', chat)
    chat = _RE_DONE_FILE_DESC.sub(lambda m: '\n' if m.group(0).startswith('\n') else '', chat)
    chat = _RE_ACTION_WITH_SIZE.sub('', chat)
    chat = _RE_FILE_WITH_SIZE.sub('', chat)
    chat = _RE_FILENAME_DASH.sub('', chat)
    # 清理多余空行
    while '\n\n\n' in chat:
        chat = chat.replace('\n\n\n', '\n\n')
    return chat.strip(), has_exec


def _is_tool_failure(result: str) -> bool:
    if not result:
        return False
    markers = ("Traceback", "[stderr]", "exit=-", "exit=1", "exit=2", "工具执行失败", "安全策略", "[异常]", "[超时]")
    return any(m in result for m in markers)


def _failure_signature(result: str) -> str:
    import hashlib
    for line in result.splitlines():
        if any(k in line for k in ("Error", "Exception", "exit=", "失败", "Traceback")):
            return hashlib.md5(line.strip().encode()).hexdigest()[:12]
    return hashlib.md5(result[:120].encode()).hexdigest()[:12]


def _failure_strategy_hint(result: str) -> str:
    """根据错误类型返回策略切换提示"""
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
    if len(recent_fail_sigs := []) >= 2:  # 无法被外部访问，这里是故意在内部用的
        pass
    return "上次策略失败。请换一种方法：更换工具、更换参数、或拆分为更小的步骤。"



def _collect_artifacts_fast(work_dir: str) -> list[dict]:
    """收集工作目录中的产物文件"""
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


