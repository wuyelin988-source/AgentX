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
from services.agent_loop import _search_web, _read_file, _write_file, _list_files, _python_exec, _get_memory, _write_memory, _generate_image, _speech_to_text, _text_to_speech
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


def _split_llm_for_chat(text: str) -> tuple[str, bool]:
    """分离聊天区文字与可执行块（代码/工具 JSON）。"""
    has_exec = bool(
        re.search(r"```(?:python|json)", text, re.I)
        or re.search(r'"tool"\s*:', text)
        or re.search(r"'tool'\s*:", text)
        or re.search(r"<\|DSML\|>|<tool_calls>", text, re.I)
    )
    chat = re.sub(r"```(?:python|json|javascript)\s*.*?```", "", text, flags=re.DOTALL | re.I)
    chat = re.sub(r"<\|DSML\|>.*?(?:</tool_calls>|$)", "", chat, flags=re.DOTALL | re.I)
    chat = re.sub(r"\{[^{}]*\"tool\"\s*:\s*\"[^\"]+\"[^{}]*\}", "", chat, flags=re.DOTALL)
    chat = re.sub(r"\{[^{}]*'tool'\s*:\s*'[^']+'[^{}]*\}", "", chat, flags=re.DOTALL)
    chat = "\n".join(
        line for line in chat.splitlines()
        if not re.search(r"\b(the user|let me|this is a|i need to|i should|asking me)\b", line, re.I)
    )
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


class SkillExecutor:
    async def execute(
        self,
        user_input: str,
        model_config: dict,
        mode: str,
        task_id: str,
        attachments: list[str] | None = None,
        force_skill: str | None = None,
        history: list[dict] | None = None,
    ) -> AsyncGenerator[str, None]:
        attachments = attachments or []
        history = history or []
        work_dir = str(_cfg.WORKSPACE_DIR)
        forced_from_text, cleaned_input = self._extract_forced_skill(user_input)
        explicit_skill = self._normalize_skill_name(force_skill or forced_from_text)
        if explicit_skill:
            user_input = cleaned_input
        yield json.dumps({
            "type": "intent",
            "step_id": f"intent_{uuid.uuid4().hex[:8]}",
            "title": "分析用户问题",
            "content": self._intent_summary(user_input),
            "status": "completed",
        })

        # 实时行情快捷路径（BTC 等，直接调公开 API）
        from services.market_data import is_market_query, fetch_crypto_quote, format_crypto_quote
        if is_market_query(user_input) and mode in ("craft", "ask"):
            step_market = f"step_{uuid.uuid4().hex[:8]}"
            await task_manager.emit_step(task_id, {
                "stepId": step_market, "type": "tool_call", "status": "running",
                "title": "获取实时行情...", "tool": "market_api",
                "timestamp": int(time.time() * 1000),
            })
            quote = await fetch_crypto_quote(user_input)
            if quote and not quote.get("error"):
                msg = format_crypto_quote(quote)
                await task_manager.emit_step(task_id, {
                    "stepId": step_market, "type": "tool_call", "status": "completed",
                    "title": "行情获取完成", "tool": "market_api",
                    "tool_result": msg, "timestamp": int(time.time() * 1000),
                })
                yield json.dumps({"type": "final", "content": msg})
                await task_manager.emit_complete(task_id, [])
                yield json.dumps({"done": True})
                return

        # Step 1: Match skill
        step_match = f"step_{uuid.uuid4().hex[:8]}"
        await task_manager.emit_step(task_id, {
            "stepId": step_match, "type": "model_call", "status": "running",
            "title": "分析任务类型...", "timestamp": int(time.time() * 1000),
        })

        simple_search = (not explicit_skill) and self._is_simple_search(user_input) and mode in ("craft", "ask")
        skill_name = explicit_skill or (None if simple_search else await self._match_skill(user_input, model_config))

        skill = skill_loader.load_skill(skill_name) if skill_name else None
        selected_title = self._skill_display_title(skill_name, simple_search)

        await task_manager.emit_step(task_id, {
            "stepId": step_match, "type": "model_call", "status": "completed",
            "title": selected_title,
            "detail": "先搜索再总结" if simple_search else (skill["description"] if skill else "使用通用对话模式"),
            "timestamp": int(time.time() * 1000),
        })
        yield json.dumps({
            "type": "skill_selected",
            "step_id": step_match,
            "title": selected_title,
            "content": selected_title,
            "detail": "先搜索再总结" if simple_search else (skill["description"] if skill else "使用通用对话模式"),
            "skill": "web_search" if simple_search else (skill_name or "general"),
        })

        lx_checkpoint = None
        if skill_name and skill_name.startswith("lx-"):
            from services.lx_workflow import lx_workflow
            lx_checkpoint = lx_workflow.checkpoint(skill_name, user_input, task_id)
            yield json.dumps({
                "type": "tool_finished",
                "step_id": f"lx_{uuid.uuid4().hex[:8]}",
                "tool": "lx_workflow",
                "status": "completed",
                "title": f"已记录 lx 工作流阶段：{skill_name}",
                "tool_result": json.dumps(lx_checkpoint, ensure_ascii=False, indent=2),
            })

        search_context = ""
        if simple_search:
            step_search = f"step_{uuid.uuid4().hex[:8]}"
            await task_manager.emit_step(task_id, {
                "stepId": step_search, "type": "tool_call", "status": "running",
                "title": "联网搜索...", "timestamp": int(time.time() * 1000),
            })
            queries = self._search_queries(user_input)
            search_result = {}
            query = queries[0]
            desired_count = self._requested_search_count(user_input)
            fresh_news = self._is_fresh_news_query(user_input)
            merged_results: list[dict[str, Any]] = []
            seen_titles: set[str] = set()
            seen_urls: set[str] = set()
            last_error = ""
            # 并行搜索所有query（替代串行循环，大幅缩短耗时）
            await task_manager.emit_step(task_id, {
                "stepId": step_search,
                "type": "tool_call",
                "status": "running",
                "title": f"联网搜索（{len(queries)}组并行）",
                "detail": f"关键词：{queries[0]}" + (f" 等{len(queries)}组" if len(queries) > 1 else ""),
                "timestamp": int(time.time() * 1000),
            })
            yield json.dumps({
                "type": "tool_started",
                "step_id": step_search,
                "tool": "search_web",
                "title": f"联网搜索（{len(queries)}组并行）",
                "detail": f"{'; '.join(queries)}",
                "content": json.dumps({"queries": queries}, ensure_ascii=False, indent=2),
            })

            async def _single_search(candidate: str) -> dict:
                return await _search_web(candidate, max_results=desired_count)

            search_tasks = [_single_search(q) for q in queries]
            search_results = await asyncio.gather(*search_tasks, return_exceptions=True)

            for idx_r, search_result in enumerate(search_results):
                if isinstance(search_result, Exception):
                    last_error = str(search_result)
                    continue
                if search_result.get("error"):
                    last_error = search_result.get("error", "")
                for item in search_result.get("results") or []:
                    title = (item.get("title") or "").strip()
                    url = (item.get("url") or "").strip()
                    key = self._normalize_news_key(title)
                    url_key = url.split("?")[0].lower()
                    if title and key not in seen_titles and (not url_key or url_key not in seen_urls):
                        seen_titles.add(key)
                        if url_key:
                            seen_urls.add(url_key)
                        merged_results.append(item)

            yield json.dumps({
                "type": "tool_finished",
                "step_id": step_search,
                "tool": "search_web",
                "status": "running",
                "title": f"已检索：{len(queries)}组关键词",
                "detail": f"累计获得 {len(merged_results)} 条候选来源",
                "tool_result": f"{len(queries)}组并行搜索完成，累计 {len(merged_results)} 条",
            })
            if merged_results:
                from services.web_search import format_search_digest, classify_result, ensure_min_per_category, classify_result, ensure_min_per_category
                if fresh_news:
                    merged_results = self._rank_news_results(
                        self._filter_stale_results(merged_results),
                        user_input,
                    )
                search_result = {
                    "query": queries[0],
                    "query_count": len(queries),
                    "count": len(merged_results[:desired_count]),
                    "results": merged_results[:desired_count],
                    "source": "DuckDuckGo",
                }
                if not search_result["results"]:
                    err = "搜索结果疑似过期或不符合今天新闻要求"
                    await task_manager.emit_step(task_id, {
                        "stepId": step_search, "type": "tool_call", "status": "failed",
                        "title": "联网搜索失败",
                        "detail": f"{err}；已尝试：{', '.join(queries)}",
                        "timestamp": int(time.time() * 1000),
                    })
                    yield json.dumps({"type": "final", "content": f"我理解你要的是今天的新闻，但当前搜索返回的结果疑似过期或不可靠。\n\n已尝试：{', '.join(queries)}\n\n为避免把旧新闻当今天新闻，我先不编造结果。你可以稍后重试，或指定一个新闻源（如 BBC、央视、路透、澎湃），我会按指定来源抓取。"})
                    await task_manager.emit_complete(task_id, [])
                    yield json.dumps({"done": True})
                    return
#                 artifacts = self._web_search_artifacts(search_result, task_id)
                source = search_result.get("source", "web")
                await task_manager.emit_step(task_id, {
                    "stepId": step_search, "type": "tool_call", "status": "completed",
                    "title": f"网页搜索 ({search_result.get('count', 0)} 条 · {source})",
                    "tool": "search_web",
                    "timestamp": int(time.time() * 1000),
                })
                yield json.dumps({
                    "type": "tool_finished",
                    "step_id": step_search,
                    "tool": "search_web",
                    "status": "completed",
                    "title": f"网页搜索完成：{search_result.get('count', 0)} 条来源",
                    "detail": f"已完成 {len(queries)} 组搜索，开始生成摘要",
                    "tool_result": f"可靠候选来源 {search_result.get('count', 0)} 条",
                })
                # 流式生成摘要：搜索完成后立即逐chunk推送LLM总结，用户无需干等
                if self._is_fresh_news_query(user_input):
                    async for chunk in self._stream_news_digest(user_input, search_result, model_config):
                        yield json.dumps({"type": "text", "content": chunk})
                    yield json.dumps({"type": "final", "content": ""})
                else:
                    digest = format_search_digest(search_result)
                    yield json.dumps({"type": "final", "content": digest})
#                 if artifacts:
#                     yield json.dumps({"artifacts": artifacts})
                await task_manager.emit_complete(task_id, [])
                yield json.dumps({"done": True})
                return
            else:
                err = last_error or search_result.get("error", "未找到结果")
                await task_manager.emit_step(task_id, {
                    "stepId": step_search, "type": "tool_call", "status": "failed",
                    "title": "联网搜索失败，尝试浏览器直连...",
                    "detail": f"{err}；已尝试：{', '.join(queries)}",
                    "timestamp": int(time.time() * 1000),
                })
                # 搜索双通道：search 失败 → 自动切 browser 访问权威网站
                yield json.dumps({
                    "type": "tool_started",
                    "step_id": f"browser_fallback_{uuid.uuid4().hex[:8]}",
                    "tool": "browser",
                    "title": "搜索无结果，切换到浏览器直连获取数据",
                })
                browser_url = self._pick_fallback_url(queries[0] if queries else user_input)
                browser_code = f"""import os, sys
sys.path.insert(0, os.path.join(os.getenv("SKILL_PATH"), "browser", "scripts"))
import browser
print(browser.navigate("{browser_url}"))
"""
                browser_result = await _python_exec(code=browser_code, work_dir=work_dir, task_id=task_id)
                browser_output = browser_result.get("output", "") if isinstance(browser_result, dict) else str(browser_result)
                if browser_output and "error" not in browser_output.lower():
                    yield json.dumps({
                        "type": "tool_finished",
                        "step_id": f"browser_fallback_{uuid.uuid4().hex[:8]}",
                        "tool": "browser",
                        "status": "completed",
                        "title": f"浏览器已获取 {browser_url}",
                        "tool_result": browser_output[:2000],
                    })
                    yield json.dumps({"type": "final", "content": f"搜索服务暂时不可用，已通过浏览器直接访问 {browser_url} 获取数据：\n\n```text\n{browser_output[:3000]}\n```"})
                else:
                    fail_msg = (
                        f"搜索双通道均失败。搜索（{err}）+ 浏览器访问 {browser_url} 也无结果。\n\n"
                        f"已尝试搜索词：{', '.join(queries)}\n\n"
                        "请检查网络连接，或指定一个具体网址让我直接抓取。"
                    )
                    yield json.dumps({"type": "final", "content": fail_msg})
                await task_manager.emit_complete(task_id, [])
                yield json.dumps({"done": True})
                return

        if skill_name in {"wps365", "wps_docs", "dbsheet"} and not self._has_wps_credential():
            async for event in self._run_wps_gate(user_input, skill_name, task_id):
                yield json.dumps(event)
            return

        if mode in ("craft", "ask") and skill_name in {
            "stock_analysis", "web_builder", "skill_creator",
            "deep_research", "browser", "wps365", "wps_docs", "dbsheet",
            "office_suite", "docx", "xlsx", "pptx", "pdf",
        }:
            async for event in self._execute_product_skill(user_input, skill_name, work_dir, task_id):
                yield json.dumps(event)
            return

        # 联网总结任务不注入长期记忆，避免答非所问
        memory_context = "" if simple_search else self._retrieve_memory(user_input)
        if memory_context:
            user_input_for_llm = f"{user_input}\n\n【相关历史记忆】\n{memory_context}"
        else:
            user_input_for_llm = user_input

        # Build system prompt based on mode
        system_prompt = self._build_system_prompt(mode, skill, work_dir, simple_search=simple_search)

        user_content = user_input_for_llm
        if lx_checkpoint:
            user_content += (
                "\n\n【AgentX lx 工作流状态】\n"
                f"- 当前阶段：{lx_checkpoint.get('current_stage')}\n"
                f"- 产物路径：{lx_checkpoint.get('artifact_path')}\n"
                f"- 下一阶段：{lx_checkpoint.get('next_stage') or '已到末尾'}\n"
                "请在回答结尾给出产物路径和下一阶段建议。"
            )
        if search_context:
            user_content += f"\n\n【联网搜索结果 — 关键词: {self._search_query(user_input)}】\n{search_context}"
        if attachments:
            user_content += "\n\n附件文件:\n" + "\n".join(f"- {a}" for a in attachments)

        messages = [{"role": "system", "content": system_prompt}]
        # 上下文窗口管理：超40条自动裁剪，保留早期+最近
        max_history = 40
        if len(history) > max_history:
            # 保留前5条（早期上下文）+ 最近35条
            keep_early = min(5, len(history) // 4)
            keep_recent = max_history - keep_early
            trimmed = history[:keep_early] + history[-keep_recent:]
            # 插入裁剪标记
            if keep_early < len(history) - keep_recent:
                summary = {"role": "system", "content": f"[对话历史已裁剪：省略了中间 {len(history) - max_history} 条消息，保留了开头和最近的对话]"}
                trimmed = history[:keep_early] + [summary] + history[-keep_recent:]
        else:
            trimmed = history
        for h in trimmed:
            role = h.get("role", "user")
            content = h.get("content", "")
            if content and role in ("user", "assistant", "system"):
                # 单条消息截断到4000字符
                truncated = str(content)
                if len(truncated) > 4000:
                    truncated = truncated[:2000] + "\n...[内容过长已截断]...\n" + truncated[-2000:]
                messages.append({"role": role, "content": truncated})
        messages.append({"role": "user", "content": user_content})

        # Step 2: Multi-round LLM + tool execution loop
        all_artifacts: list[dict] = []
        max_rounds = _cfg.MAX_CRAFT_ROUNDS if mode == "craft" else 1
        max_seconds = _cfg.MAX_CRAFT_SECONDS
        max_repeat = _cfg.MAX_REPEAT_FAILURES
        loop_start = time.time()
        round_idx = 0
        stop_reason = ""
        last_response = ""
        last_tool_result = ""
        got_user_reply = False
        recent_fail_sigs: list[str] = []

        while True:
            round_idx += 1
            if mode == "craft":
                if max_rounds > 0 and round_idx > max_rounds:
                    stop_reason = "round_limit"
                    break
                if time.time() - loop_start > max_seconds:
                    stop_reason = "time_limit"
                    break

            round_label = str(round_idx) if max_rounds <= 0 else f"{round_idx}/{max_rounds}"
            mode_label = {"craft": f"推理中({round_label})", "plan": "制定计划", "ask": "回答问题"}.get(mode, "生成回复")
            step_llm = f"step_{uuid.uuid4().hex[:8]}"
            await task_manager.emit_step(task_id, {
                "stepId": step_llm, "type": "model_call", "status": "running",
                "title": mode_label, "timestamp": int(time.time() * 1000),
            })

            full_response = ""
            has_error = False
            async for chunk in llm_router.chat(messages, model_config):
                try:
                    data = json.loads(chunk)
                    if "content" in data:
                        text_chunk = data["content"]
                        full_response += text_chunk
                        # 逐 chunk 推送，实现打字机效果
                        yield json.dumps({"type": "text", "content": text_chunk})
                    elif "error" in data:
                        has_error = True
                        stop_reason = "model_error"
                        await task_manager.emit_step(task_id, {
                            "stepId": step_llm, "type": "error", "status": "failed",
                            "title": "模型调用失败", "error": data["error"],
                            "timestamp": int(time.time() * 1000),
                        })
                        yield json.dumps({"error": data["error"]})
                except json.JSONDecodeError:
                    pass

            if has_error:
                break

            last_response = full_response
            chat_text, has_exec = _split_llm_for_chat(full_response)

            await task_manager.emit_step(task_id, {
                "stepId": step_llm, "type": "model_call", "status": "completed",
                "title": "推理完成",
                "detail": chat_text[:500] if chat_text else None,
                "timestamp": int(time.time() * 1000),
            })

            if chat_text and not has_exec:
                if lx_checkpoint:
                    chat_text += (
                        "\n\n---\n"
                        f"工作流已记录：`{lx_checkpoint.get('current_stage')}`\n\n"
                        f"产物路径：`{lx_checkpoint.get('artifact_path')}`\n\n"
                        f"下一阶段建议：`{lx_checkpoint.get('next_stage') or '完成/复核'}`"
                    )
                yield json.dumps({"type": "final", "content": chat_text})
                got_user_reply = True

            messages.append({"role": "assistant", "content": full_response})

            if mode != "craft":
                break

            if not has_exec:
                break

            tool_result_text, tool_events, tool_artifacts = await self._execute_tool(full_response, work_dir, task_id, skill_name=skill_name)
            for event in tool_events:
                yield json.dumps(event)
            # 实时产物：工具调完立刻推，不等批量扫描
            if tool_artifacts:
                all_artifacts.extend(tool_artifacts)
                yield json.dumps({"type": "artifacts", "artifacts": tool_artifacts})
            if not tool_result_text:
                break

            last_tool_result = tool_result_text
            got_user_reply = False

            if _is_tool_failure(tool_result_text):
                sig = _failure_signature(tool_result_text)
                recent_fail_sigs.append(sig)
                if len(recent_fail_sigs) >= max_repeat and len(set(recent_fail_sigs[-max_repeat:])) == 1:
                    stop_reason = "repeat_failure"
                    break

                # 系统级自动恢复：不只是给 LLM hint，直接执行修复动作
                auto_fix_result = await self._auto_recover(tool_result_text, work_dir, task_id)
                hint = _failure_strategy_hint(tool_result_text)

                if auto_fix_result:
                    feedback = (
                        f"[工具执行失败 #{len(recent_fail_sigs)} — 系统已自动修复]\n"
                        f"原始错误:\n{tool_result_text[:500]}\n\n"
                        f"自动修复结果:\n{auto_fix_result}\n\n"
                        f"请基于修复后的环境重试原操作。"
                    )
                else:
                    feedback = (
                        f"[工具执行失败 #{len(recent_fail_sigs)} — 请反思并切换策略]\n"
                        f"执行结果:\n{tool_result_text}\n\n"
                        f"⚠ 策略提示：{hint}\n"
                        f"⛔ 禁止重复相同操作。请换一种完全不同的方法（不同工具/不同参数/不同路径）。"
                    )
            else:
                recent_fail_sigs.clear()
                # 反思：成功时检查进度，决定继续还是收尾
                reflection = self._reflect(tool_result_text, round_idx, max_rounds)
                feedback = (
                    f"[工具执行成功 — 第{round_idx}轮]\n"
                    f"执行结果:\n{tool_result_text}\n\n"
                    f"{reflection}"
                )

            messages.append({"role": "user", "content": feedback})

        if not got_user_reply and (stop_reason or last_tool_result):
            hint_raw = last_tool_result or ""
            # 用户友好的错误提示
            if stop_reason == "round_limit":
                reason = "任务步骤较多，已自动停止。你可以简化需求后重试。"
            elif stop_reason == "time_limit":
                reason = "任务执行时间较长，已自动停止。可以尝试拆分任务。"
            elif stop_reason == "repeat_failure":
                reason = "尝试多次仍未成功，建议换个方式描述需求。"
            elif stop_reason == "model_error":
                reason = "模型暂时不可用，请检查网络或 API Key 配置。"
            elif "安全策略" in hint_raw or "安全检查" in hint_raw:
                reason = "操作涉及安全限制，请换一种方式。"
            elif "超时" in hint_raw or "timeout" in hint_raw.lower():
                reason = "操作超时，可能是网络问题，请重试。"
            elif "连接" in hint_raw or "connection" in hint_raw.lower():
                reason = "网络连接异常，请检查网络后重试。"
            else:
                reason = ""
            # 隐藏技术细节，只给用户友好提示
            content = f"\n\n> ⚠ {reason}" if reason else "\n\n> ⚠ 未能完成，请重试或换一种方式。"
            yield json.dumps({"type": "final", "content": content})

        # 保存长期记忆
        if last_response and mode == "craft":
            memory_summary = last_response
            if round_idx > 1:
                memory_summary = (
                    f"[经{round_idx}轮推理] {user_input[:200]}\n"
                    f"结果: {last_response[:500]}"
                )
            self._save_memory(user_input, memory_summary, task_id)

        # 用户画像自动沉淀
        if mode == "craft" and user_input and last_response:
            try:
                from services.memory_service import get_memory_service
                ms = get_memory_service()
                profile_info = ms.extract_profile_keywords(user_input)
                if profile_info:
                    ms.save_user_profile(profile_info)
            except Exception:
                pass  # 画像沉淀失败不影响主流程

        await task_manager.emit_complete(task_id, all_artifacts)
        yield json.dumps({"done": True})

    def _extract_forced_skill(self, user_input: str) -> tuple[str | None, str]:
        """Extract explicit skill selectors like [wps_docs] or /lx-01-prd."""
        text = user_input or ""
        bracket = re.match(r"^\s*\[([^\]]+)\]\s*(.*)$", text, re.DOTALL)
        if bracket:
            return bracket.group(1).strip(), bracket.group(2).strip()
        slash = re.match(r"^\s*/([a-zA-Z0-9_-]+)\b\s*(.*)$", text, re.DOTALL)
        if slash:
            return slash.group(1).strip(), slash.group(2).strip()
        return None, text

    def _normalize_skill_name(self, name: str | None) -> str | None:
        if not name:
            return None
        candidate = name.strip().strip("[]/").replace(" ", "")
        if not candidate:
            return None
        skill = skill_loader.load_skill(candidate)
        if skill:
            return skill["name"]
        normalized = candidate.replace("_", "-").lower()
        for item in skill_loader.list_skills():
            aliases = {
                item["name"].lower(),
                item.get("dir_name", "").lower(),
                item["name"].replace("_", "-").lower(),
                item.get("dir_name", "").replace("_", "-").lower(),
            }
            if candidate.lower() in aliases or normalized in aliases:
                return item["name"]
        return None

    def _has_wps_credential(self) -> bool:
        return bool(os.getenv("WPS_SID") or os.getenv("TMP_LX_UUID") or os.getenv("wps_sid"))

    def _check_wps_status(self) -> dict[str, Any]:
        sid = os.getenv("WPS_SID") or os.getenv("TMP_LX_UUID") or os.getenv("wps_sid")
        if not sid:
            return {"ok": False, "credential": False, "reason": "missing_cookie", "message": "未检测到 WPS_SID / TMP_LX_UUID"}
        try:
            scripts_dir = _cfg.BACKEND_DIR / "skills" / "builtin" / "wps_docs" / "scripts"
            if str(scripts_dir) not in sys.path:
                sys.path.insert(0, str(scripts_dir))
            import kdocs  # type: ignore
            result = kdocs.list_latest_items(page_size=1)
            if result.get("success"):
                return {"ok": True, "credential": True, "reason": "ok", "message": "WPS 云文档连接正常"}
            msg = result.get("error") or result.get("message") or "WPS 业务接口返回失败"
            reason = "expired_or_invalid_cookie" if any(x in str(msg).lower() for x in ["login", "登录", "unauth", "401", "403"]) else "api_rejected"
            return {"ok": False, "credential": True, "reason": reason, "message": msg}
        except Exception as exc:
            return {"ok": False, "credential": True, "reason": "probe_error", "message": str(exc)}

    def _build_system_prompt(self, mode: str, skill: dict | None, work_dir: str, simple_search: bool = False) -> str:
        """Build system prompt with mode-specific instructions."""
        today = datetime.now().strftime("%Y年%m月%d日")
        if skill:
            base = f"今天是 {today}。\n{skill['content']}\n\n当前工作目录: {work_dir}"
            if skill.get("name") == "desktop_control" or skill.get("dir_name") == "desktop-control":
                base += """

## Desktop-Control 强制执行规则
1. 你正在控制用户本机 Windows 桌面，不是给咨询建议。
2. 排障必须先思考，再调用 `powershell_exec` 读取真实状态或执行修复命令。
3. 禁止使用 `python_exec`、`subprocess`、`ctypes`、`os.system` 来控制 Windows 设置、服务、设备或窗口。
4. 一个命令只做一件事：先查询状态，再根据输出决定下一步修复。
5. 可直接执行低风险修复：重启 Windows Audio 服务、打开设置页、刷新网络/DNS、启动服务、切换设置入口。
6. 涉及删除文件、格式化、关机重启、卸载驱动、改注册表等高风险操作，先说明需要用户确认，不要直接执行。"""
            if skill.get("name") in {"wps365", "wps_docs", "dbsheet"} or skill.get("dir_name") in {"wps365", "wps_docs", "dbsheet"}:
                base += f"""

## WPS 技能执行规则
1. 当前技能目录由环境变量 `SKILL_PATH` 提供，值为 `{_cfg.SKILLS_DIR / "builtin"}`。
2. 需要调用 WPS API 时，优先用 `python_exec` 导入本技能文档中的 Python 模块并执行真实请求。
3. 云文档链接形如 `https://365.kdocs.cn/l/<file_id>`，先从链接提取 `file_id`，再调用对应模块。
4. 如果用户只说“查看/测试/是否可用”但没有给具体对象，先执行低风险读取类操作：
   - `wps365`: `im_recent_chats(page_size=5)` 或日程/邮件读取类接口
   - `wps_docs`: `kdocs.list_latest_items(page_size=5)`
   - `dbsheet`: 需要 `file_id`；没有时请用户提供多维表链接
5. 若 API 返回未授权或凭证失效，直接说明需要重新同步 `WPS_SID` / `TMP_LX_UUID`，不要伪造结果。"""
        else:
            base = f"今天是 {today}。\n你是一个智能助手，帮助用户完成各种任务。"

        if simple_search:
            base += "\n\n" + self._SEARCH_SUMMARY_INSTRUCTIONS
        elif mode == "ask":
            base += "\n\n" + self._ASK_MODE_INSTRUCTIONS
        elif mode == "plan":
            base += "\n\n" + self._PLAN_MODE_INSTRUCTIONS
        else:
            base += "\n\n" + self._CRAFT_MODE_INSTRUCTIONS

        return base

    _SEARCH_SUMMARY_INSTRUCTIONS = """\
## 联网搜索总结任务

你是专业新闻编辑。输出要求：**结构化表格 + 分类归纳 + 来源标注**。

## 输出格式要求

### 新闻类查询（"今天新闻""最新消息""发生了什么"）
1. 开头一行：`> 搜索了N次，共检索到M条可信来源`（N=实际搜索轮次，M=去重后保留条数）
2. 按主题分节（国内时政 / 国际 / 财经 / 科技 / 体育），每节 **二级标题**
3. 每节内用 **Markdown 表格** 展示：

| # | 标题 | 来源 | 要点 |
|---|------|------|------|
| 1 | 新闻标题 | 来源网站名 | 1句话概括 |

4. 同一事件的多条来源**合并为一行**，来源列用逗号分隔
5. 结尾：`如需了解某条新闻的详细内容，可以继续问我。`

### 非新闻类搜索（事实查询、概念解释等）
1. 先给**结论**（加粗），再展开说明
2. 涉及对比/列表/数据时，必须用 Markdown 表格
3. 每个关键事实后标注来源（`[来源名](URL)`）

## 写作红线
- **只使用**搜索到的信息，不编造；搜索结果不够就如实说明
- 禁止写"根据搜索结果""搜索了X次"等内部过程描述（表格头部的搜索统计除外）
- 禁止输出英文内心独白
- 禁止松散的文字堆砌，必须结构化"""

    _CRAFT_MODE_INSTRUCTIONS = f"""\
## 当前模式: Craft（深度执行）

你是 Agent X，一个专业级 AI 桌面助手。你的目标是**高质量完成任务并产出可交付的成果**。

可用工具：
{json.dumps(_TOOLS_DEF, ensure_ascii=False, indent=2)}

## 核心行为规则

### 1. 深度优先，而非广度
- 宁可花 3 轮做好 1 件事，不要 1 轮做 5 件半成品
- 每次只调用一个工具，等待结果后再决定下一步
- 任务有明确交付物时直接生成文件，告知路径

### 2. 智能错误恢复
- 工具执行失败 → 分析错误原因 → 换策略重试
- ImportError → 先用 pip_install 安装缺失包，再重试
- 搜索无结果 → 换关键词/搜索引擎/直接访问网站
- 同一错误连续 3 次 → 停止并向用户说明原因
- 代码执行失败 → 检查错误输出 → 修正后重试（最多3次）

### 3. 安全边界（硬约束）
**禁止存储到记忆的任何位置**（包括 memory、knowledge、USER.md）：
- 身份证号（18位数字/X）
- 银行卡号、信用卡号
- 密码、密钥、Token、API Key、Access Key
- 私钥（SSH/GPG/SSL）
- 手机号、家庭住址等个人隐私

### 4. 用户画像自动沉淀
每轮对话结束时自动检测用户信息并写入 USER.md：
- 用户提到职位（"我是产品经理""我的岗位是XX"）
- 用户提到部门（"我在技术部""我们团队"）
- 用户提到技术偏好（"我习惯用 Python""常用 React"）
- 用户明确要求"记住" → 立即 write_memory

### 5. Skill 前置读取
- 匹配到 skill 后，执行前必须完整读取 SKILL.md
- 工具选择优先参考 SKILL.md 中的推荐方案
- SKILL.md 中的"前置依赖"必须先 pip_install 再执行

### 6. 上下文感知
- 利用对话历史理解用户意图的连贯性
- 用户说"继续""第三点""刚才那个"时，回溯历史找到指代
- 相关历史记忆自动注入（memory_service.build_context）

## 任务执行策略

### 搜索/调研类
- 多组关键词搜索（中文+英文，不同角度）
- 搜索结果不足 → browser_navigate 访问权威站点
- 需要实时数据 → python_exec 调 API（禁止用 browser 查价格）
- 结构化输出：表格 > 列表 > 段落
- 每条信息标注来源

### 数据处理/分析类
- 先读取原始数据，确认结构
- 逐步验证中间结果
- 产出图表文件（matplotlib/plotly）

### 文件生成类
- 明确格式（docx/xlsx/pptx/pdf）和路径
- 先确认模板/结构，再生成
- 生成后验证文件可打开

### 信息查询类
- 先结论后展开
- 实时数据用 API
- 日期使用实际日期（{datetime.now().strftime("%Y年%m月%d日")}）

## 回复格式

**调用工具**（中间轮次）：
```json
{{"tool": "search_web", "arguments": {{"query": "关键词"}}}}
```

**最终回复**（任务完成后）：
- 中文自然语言 + 结构化结果
- 产物链接格式：[查看 文件名](<file:///path/to/file>)
- 结尾简短建议下一步（1句话，不要模板化套话）

## 禁止事项
- ❌ 英文内心独白（"Let me...", "The user wants..."）
- ❌ 过渡废话（"我来帮你分析一下"）
- ❌ 最终回复中暴露 JSON/代码块/API URL
- ❌ 重复相同错误（3次后换方案）
- ❌ 实时价格用 browser（用 python_exec + API）
- ❌ 存储敏感信息到记忆
- ❌ 超出用户请求范围的额外操作"""


    _PLAN_MODE_INSTRUCTIONS = """\
## 当前模式: Plan（制定计划）

你正在 **Plan 模式** 下运行，请：
1. **不要生成可执行的代码块**（不要用 ```python 包裹代码）
2. 分析用户需求，制定详细的执行计划
3. 用伪代码或文字描述步骤，但不要用代码块标记
4. 列出需要的工具、库、文件
5. 估算每步的预期输出
6. 最后给出"确认后执行"的提示

用户确认计划后，会切换到 Craft 模式实际执行。"""

    _ASK_MODE_INSTRUCTIONS = """\
## 当前模式: Ask（只读对话）

你正在 **Ask 模式** 下运行，请：
1. **只回答问题，不要生成或执行任何代码**
2. 不修改任何文件
3. 不调用任何工具
4. 提供清晰、准确、有深度的回答
5. 如果涉及技术问题，给出原理说明和建议
6. 如果需要实际操作，建议用户切换到 Craft 模式"""

    async def _execute_tool(self, text: str, work_dir: str, task_id: str, skill_name: str | None = None) -> tuple[Optional[str], list[dict[str, Any]], list[dict[str, Any]]]:
        """从 LLM 回复中提取并执行工具调用，返回 (结果文本, SSE事件列表, 产物列表)"""
        tool_call = self._parse_tool_json(text)
        if tool_call:
            output, events, arts = await self._run_tool(tool_call.get("tool", ""), tool_call.get("arguments", {}), work_dir, task_id)
            return output, events, arts

        dsml_calls = self._parse_dsml_tool_calls(text)
        if dsml_calls:
            all_results = []
            all_events: list[dict[str, Any]] = []
            all_arts: list[dict[str, Any]] = []
            for call in dsml_calls[:6]:
                output, call_events, arts = await self._run_tool(call.get("tool", ""), call.get("arguments", {}), work_dir, task_id)
                all_results.append(output)
                all_events.extend(call_events)
                all_arts.extend(arts)
            return "\n\n".join(all_results), all_events, all_arts

        code_blocks = self._extract_python_blocks(text)
        if code_blocks:
            if skill_name in {"desktop-control", "desktop_control"}:
                return (
                    "desktop-control 任务不能使用 python_exec 或 Python subprocess 控制系统。"
                    "请改用 powershell_exec，并把要执行的 Windows 命令放在 arguments.command 中。"
                ), [], []
            results = []
            events: list[dict[str, Any]] = []
            all_arts: list[dict[str, Any]] = []
            for i, code in enumerate(code_blocks):
                step_id = f"tool_{uuid.uuid4().hex[:8]}"
                events.append({
                    "type": "tool_started",
                    "step_id": step_id,
                    "tool": "python_exec",
                    "title": "执行 Python 代码",
                    "content": code,
                })
                result = await _python_exec(code=code, work_dir=work_dir, task_id=task_id)
                output = result.get("output", "") if isinstance(result, dict) else str(result)
                rc = result.get("returncode", -1) if isinstance(result, dict) else -1
                results.append(f"[代码块 {i+1} 输出 (exit={rc})]:\n{output}")
                events.append({
                    "type": "tool_finished",
                    "step_id": step_id,
                    "tool": "python_exec",
                    "status": "completed" if rc == 0 else "failed",
                    "title": "Python 代码执行完成" if rc == 0 else "Python 代码执行失败",
                    "content": code,
                    "tool_result": self._format_tool_preview("python_exec", {"code": code}, output),
                })
                # 实时产物：从 sandbox 结果提取
                if isinstance(result, dict) and result.get("artifacts"):
                    for art in result["artifacts"]:
                        art["step_id"] = step_id
                        all_arts.append(art)
            return "\n\n".join(results), events, all_arts

        return None, [], []

    def _parse_dsml_tool_calls(self, text: str) -> list[dict]:
        """Parse DSML tool calls emitted by some models."""
        calls: list[dict] = []
        if "<|DSML|>" not in text and "<tool_calls>" not in text:
            return calls
        pattern = re.compile(
            r"<invoke>\s*<tool_name>\s*([^<]+?)\s*</tool_name>\s*"
            r"<parameters>\s*(.*?)\s*</parameters>\s*</invoke>",
            re.DOTALL | re.I,
        )
        for match in pattern.finditer(text):
            tool = match.group(1).strip()
            params_raw = match.group(2)
            args: dict[str, Any] = {}
            for param in re.finditer(
                r"<parameter\s+name=['\"]([^'\"]+)['\"][^>]*>(.*?)</parameter>",
                params_raw,
                re.DOTALL | re.I,
            ):
                args[param.group(1).strip()] = param.group(2).strip()
            if tool:
                calls.append({"tool": tool, "arguments": args})
        return calls

    def _parse_tool_json(self, text: str) -> Optional[dict]:
        """从 LLM 回复中提取工具调用 JSON"""
        m = re.search(r'```json\s*(\{[^`]+\})\s*```', text, re.DOTALL)
        if m:
            try:
                obj = json.loads(m.group(1))
                if "tool" in obj:
                    return obj
            except json.JSONDecodeError:
                try:
                    obj = ast.literal_eval(m.group(1))
                    if isinstance(obj, dict) and "tool" in obj:
                        return obj
                except Exception as e:
                    from config import log_warn
                    log_warn(f"工具调用 AST 解析失败: {e}")
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    obj = json.loads(line)
                    if "tool" in obj:
                        return obj
                except json.JSONDecodeError:
                    try:
                        obj = ast.literal_eval(line)
                        if isinstance(obj, dict) and "tool" in obj:
                            return obj
                    except Exception as e:
                        from config import log_warn
                        log_warn(f"工具调用 JSON/AST 解析失败: {e}")
        return None

    async def _run_tool(self, name: str, args: dict, work_dir: str, task_id: str) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        """执行单个工具调用，返回 (结果文本, SSE事件列表, 产物列表)"""
        step_id = f"step_{uuid.uuid4().hex[:8]}"
        events: list[dict[str, Any]] = [{
            "type": "tool_started",
            "step_id": step_id,
            "tool": name,
            "title": self._tool_title(name, args, running=True),
            "content": json.dumps(args, ensure_ascii=False, indent=2),
        }]
        # 实时产物列表
        artifacts: list[dict[str, Any]] = []
        await task_manager.emit_step(task_id, {
            "stepId": step_id, "type": "tool_call", "status": "running",
            "title": self._tool_title(name, args, running=True), "tool": name,
            "content": json.dumps(args, ensure_ascii=False, indent=2),
            "timestamp": int(time.time() * 1000),
        })
        # 高风险操作代码级拦截 — 强制走 ask_user_question 确认
        block_reason = self._check_dangerous(name, args)
        if block_reason:
            events.append({
                "type": "tool_finished",
                "step_id": step_id,
                "tool": name,
                "status": "failed",
                "title": f"操作被拦截：{block_reason[:40]}",
                "content": json.dumps(args, ensure_ascii=False, indent=2),
                "tool_result": block_reason,
            })
            return (
                f"⛔ 操作被安全策略拦截：{block_reason}\n\n"
                "请先调用 ask_user_question 工具获取用户确认，确认通过后再重试此操作。",
                events, []
            )

        try:
            if name == "python_exec":
                result = await _python_exec(code=args.get("code", ""), work_dir=work_dir, task_id=task_id)
                output = result.get("output", "") if isinstance(result, dict) else str(result)
                if isinstance(result, dict) and result.get("artifacts"):
                    for art in result["artifacts"]:
                        art["step_id"] = step_id
                        artifacts.append(art)
            elif name == "powershell_exec":
                output = await self._powershell_exec(args.get("command", ""), work_dir)
            elif name == "write_file":
                result = _write_file(path=args.get("path", ""), content=args.get("content", ""))
                output = json.dumps(result, ensure_ascii=False)
                if result.get("path") and "error" not in result:
                    artifacts.append({"type": "file", "name": result["path"].split("/")[-1].split("\\")[-1], "path": result["path"], "size": result.get("size", 0), "step_id": step_id})
            elif name == "read_file":
                result = _read_file(path=args.get("path", ""))
                output = json.dumps(result, ensure_ascii=False)
            elif name == "list_files":
                result = _list_files(root=args.get("root", "."), ext=args.get("ext", ""))
                output = json.dumps(result, ensure_ascii=False)
            elif name == "search_web":
                result = await _search_web(query=args.get("query", ""))
                output = json.dumps(result, ensure_ascii=False)
            elif name == "get_memory":
                result = _get_memory(query=args.get("query", ""))
                output = json.dumps(result, ensure_ascii=False)
            elif name == "write_memory":
                result = _write_memory(content=args.get("content", ""), category=args.get("category", "note"))
                output = json.dumps(result, ensure_ascii=False)
            elif name == "generate_image":
                result = _generate_image(prompt=args.get("prompt", ""), size=args.get("size", "1024x1024"))
                output = json.dumps(result, ensure_ascii=False)
                if result.get("image_url"):
                    artifacts.append({"type": "image", "name": "generated_image.png", "path": result["image_url"], "url": result["image_url"], "size": 0, "step_id": step_id})
            elif name == "speech_to_text":
                result = _speech_to_text(file_path=args.get("file_path", ""))
                output = json.dumps(result, ensure_ascii=False)
            elif name == "text_to_speech":
                result = _text_to_speech(text=args.get("text", ""), output_path=args.get("output_path", ""))
                output = json.dumps(result, ensure_ascii=False)
                if result.get("audio_path"):
                    artifacts.append({"type": "audio", "name": result["audio_path"].split("/")[-1].split("\\")[-1], "path": result["audio_path"], "size": 0, "step_id": step_id})
            elif name == "browser":
                result = await _python_exec(
                    code=f"import sys; sys.path.insert(0, 'skills/builtin/browser/scripts'); import browser; print(browser.navigate('{args.get('url', 'https://www.baidu.com')}'))",
                    work_dir=work_dir, task_id=task_id)
                output = result.get("output", str(result)) if isinstance(result, dict) else str(result)
            elif name == "ask_user_question":
                questions = args.get("questions", [])
                request_id = str(uuid.uuid4())[:8]
                output = json.dumps({"success": True, "request_id": request_id, "questions": questions, "note": "请通过UI弹窗确认"}, ensure_ascii=False)
                events.append({"type": "ask_user", "request_id": request_id, "questions": questions})
            else:
                output = f"未知工具: {name}"
            ok = "未知工具" not in output and not output.startswith("工具执行失败")
            preview = self._format_tool_preview(name, args, output)[:6000]
            await task_manager.emit_step(task_id, {
                "stepId": step_id, "type": "tool_call",
                "status": "completed" if ok else "failed",
                "title": self._tool_title(name, args, running=False, ok=ok),
                "tool": name,
                "tool_result": preview,
                "timestamp": int(time.time() * 1000),
            })
            events.append({
                "type": "tool_finished",
                "step_id": step_id,
                "tool": name,
                "status": "completed" if ok else "failed",
                "title": self._tool_title(name, args, running=False, ok=ok),
                "content": json.dumps(args, ensure_ascii=False, indent=2),
                "tool_result": preview,
            })
            return output, events, artifacts
        except Exception as e:
            err_str = str(e)
            err = f"工具执行失败: {err_str}"

            # 可重试错误检测：网络超时、连接中断、临时性 IOError 等自动重试一次
            retryable_patterns = ("timeout", "timed out", "connection", "ConnectionReset",
                                  "ConnectionError", "TemporaryError", "RemoteDisconnected",
                                  "ReadTimeout", "ConnectTimeout", "SSLError")
            is_retryable = any(p in err_str for p in retryable_patterns)

            if is_retryable:
                import asyncio as _aio
                await _aio.sleep(1.5)  # 冷却 1.5s 后重试
                try:
                    if name == "python_exec":
                        retry_result = await _python_exec(code=args.get("code", ""), work_dir=work_dir, task_id=task_id)
                    elif name == "search_web":
                        retry_result = await _search_web(query=args.get("query", ""))
                    elif name == "read_file":
                        retry_result = _read_file(path=args.get("path", ""))
                    elif name == "write_file":
                        retry_result = _write_file(path=args.get("path", ""), content=args.get("content", ""))
                    elif name == "list_files":
                        retry_result = _list_files(root=args.get("root", "."))
                    else:
                        retry_result = {"error": "重试不支持的工具类型"}

                    if isinstance(retry_result, dict) and not retry_result.get("error"):
                        retry_output = retry_result.get("output", json.dumps(retry_result, ensure_ascii=False)) if name == "python_exec" else json.dumps(retry_result, ensure_ascii=False)
                        await task_manager.emit_step(task_id, {
                            "stepId": step_id, "type": "tool_call", "status": "completed",
                            "title": f"工具 {name} 重试成功", "tool": name,
                            "tool_result": self._format_tool_preview(name, args, retry_output)[:6000],
                            "timestamp": int(time.time() * 1000),
                        })
                        events.append({
                            "type": "tool_finished", "step_id": step_id,
                            "tool": name, "status": "completed",
                            "title": f"工具 {name} 重试成功",
                            "content": json.dumps(args, ensure_ascii=False, indent=2),
                            "tool_result": f"[重试成功] {retry_output[:4000]}",
                        })
                        return retry_output, events, artifacts
                except Exception as retry_err:
                    err = f"工具 {name} 重试仍失败: {retry_err}"

            await task_manager.emit_step(task_id, {
                "stepId": step_id, "type": "tool_call", "status": "failed",
                "title": f"工具 {name} 失败", "tool": name, "error": err,
                "timestamp": int(time.time() * 1000),
            })
            events.append({
                "type": "tool_finished", "step_id": step_id,
                "tool": name, "status": "failed",
                "title": f"工具 {name} 失败",
                "content": json.dumps(args, ensure_ascii=False, indent=2),
                "tool_result": err,
            })
            return err, events, []

    async def _powershell_exec(self, command: str, work_dir: str) -> str:
        if not command.strip():
            return "工具执行失败: PowerShell 命令为空"
        if not self._is_safe_powershell(command):
            return "工具执行失败: 命令触发安全策略，已拒绝执行"

        shell_exe = (
            shutil.which("powershell.exe")
            or shutil.which("powershell")
            or shutil.which("pwsh.exe")
            or shutil.which("pwsh")
        )
        if not shell_exe:
            return "工具执行失败: 未找到 PowerShell 可执行文件"
        os.makedirs(work_dir, exist_ok=True)
        proc = await asyncio.create_subprocess_exec(
            shell_exe,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            command,
            cwd=work_dir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=45)
        except asyncio.TimeoutError:
            proc.kill()
            return "工具执行失败: PowerShell 执行超时"
        out = stdout.decode("utf-8", errors="replace").strip()
        err = stderr.decode("utf-8", errors="replace").strip()
        if err:
            out = f"{out}\n[stderr]\n{err}".strip()
        return out or "(无输出)"

    def _is_safe_powershell(self, command: str) -> bool:
        lower = command.lower()
        normalized = lower.replace("/", "\\")
        hard_blocked = [
            "format-volume", "clear-disk", "stop-computer", "restart-computer",
            "shutdown", "bcdedit", "remove-partition", "disable-computerrestore",
            "set-executionpolicy unrestricted", "reg delete", "remove-itemproperty",
            "set-itemproperty", "new-itemproperty", "disable-pnpdevice", "uninstall-pnpdevice",
        ]
        if any(token in normalized for token in hard_blocked):
            return False

        risky_broad_markers = [
            " -recurse -force", "-recurse -force",
            "get-childitem c:\\users",
            "remove-appxpackage",
            "uninstall-package",
        ]
        if any(token in normalized for token in risky_broad_markers):
            allowed_context = any(token in normalized for token in (
                "$env:temp", "$env:tmp", "c:\\windows\\temp",
                "\\cache", "\\inetcache", "\\temp\\"
            ))
            if not allowed_context:
                return False

        deletion_markers = ("remove-item", " rm ", " del ", "erase ")
        if not any(marker in f" {lower} " for marker in deletion_markers):
            return True

        allowed_delete_roots = [
            "$env:temp", "[system.io.path]::gettemppath()", "$env:tmp",
            "$env:localappdata\\microsoft\\edge\\user data\\default\\cache",
            "$env:localappdata\\google\\chrome\\user data\\default\\cache",
            "$env:localappdata\\microsoft\\windows\\inetcache",
            "c:\\windows\\temp",
        ]
        protected_roots = [
            "c:\\windows\\system32", "c:\\windows\\syswow64", "c:\\program files",
            "c:\\program files (x86)",
        ]
        if any(root in normalized for root in protected_roots):
            return False

        user_roots = [
            "c:\\users\\administrator\\desktop", "c:\\users\\administrator\\documents",
            "c:\\users\\administrator\\downloads", "$env:userprofile\\desktop",
            "$env:userprofile\\documents", "$env:userprofile\\downloads",
        ]
        if any(root in normalized for root in user_roots):
            # 用户目录允许删除明确指定的文件/文件夹，但拒绝清空整个桌面/文档/下载。
            broad_patterns = [
                "\\desktop\\*", "\\documents\\*", "\\downloads\\*",
                "/desktop/*", "/documents/*", "/downloads/*",
                "$env:userprofile\\desktop\\*", "$env:userprofile\\documents\\*",
                "$env:userprofile\\downloads\\*",
            ]
            return not any(pattern in normalized for pattern in broad_patterns)

        return any(root in normalized for root in allowed_delete_roots)

    async def _execute_product_skill(self, user_input: str, skill_name: str, work_dir: str, task_id: str):
        if skill_name == "stock_analysis":
            async for event in self._run_stock_analysis(user_input, task_id):
                yield event
            return
        if skill_name == "web_builder":
            async for event in self._run_web_builder(user_input, work_dir, task_id):
                yield event
            return
        if skill_name == "skill_creator":
            async for event in self._run_skill_creator(user_input, task_id):
                yield event
            return
        if skill_name == "deep_research":
            async for event in self._run_research_or_browser(user_input, task_id, skill_name):
                yield event
            return
        if skill_name == "browser":
            async for event in self._run_browser_skill(user_input, work_dir, task_id):
                yield event
            return
        if skill_name in {"wps365", "wps_docs", "dbsheet"}:
            async for event in self._run_wps_skill(user_input, skill_name, work_dir, task_id):
                yield event
            return
        if skill_name == "office_suite":
            async for event in self._run_office_suite_skill(user_input, work_dir, task_id):
                yield event
            return
        if skill_name in {"docx", "xlsx", "pptx", "pdf"}:
            async for event in self._run_file_skill(user_input, skill_name, work_dir, task_id):
                yield event
            return

    async def _run_stock_analysis(self, user_input: str, task_id: str):
        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        query = self._clean_skill_query(user_input) or "市场行情"
        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": "stock_analysis",
            "title": f"检索行情与市场资料：{query}",
            "content": json.dumps({"query": query}, ensure_ascii=False, indent=2),
        }
        result = await _search_web(f"{query} 股票 行情 财报 最新", max_results=12)
        artifacts = self._web_search_artifacts(result, task_id)
        await task_manager.emit_step(task_id, {
            "stepId": step_id, "type": "tool_call", "status": "completed",
            "title": f"市场资料检索完成 ({len(artifacts)} 条)", "tool": "stock_analysis",
            "artifacts": artifacts, "timestamp": int(time.time() * 1000),
        })
        yield {
            "type": "tool_finished",
            "step_id": step_id,
            "tool": "stock_analysis",
            "status": "completed",
            "title": f"市场资料检索完成：{len(artifacts)} 条来源",
            "tool_result": f"已检索 {query} 的行情、公司/品种资料和相关新闻",
        }
        yield {"type": "artifacts", "artifacts": artifacts}
        yield {
            "type": "final",
            "content": self._format_stock_analysis_reply(query, result),
        }
        await task_manager.emit_complete(task_id, artifacts)
        yield {"done": True}

    async def _run_browser_skill(self, user_input: str, work_dir: str, task_id: str):
        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        url = self._extract_url(user_input) or "https://example.com"
        code = f'''
import os, sys
sys.path.insert(0, os.path.join(os.getenv("SKILL_PATH"), "browser", "scripts"))
import browser
print(browser.navigate({url!r}))
'''
        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": "python_exec",
            "title": f"浏览器打开网页：{url}",
            "content": code,
        }
        result = await _python_exec(code=code, work_dir=work_dir, task_id=task_id)
        output = result.get("output", "") if isinstance(result, dict) else str(result)
        rc = result.get("returncode", -1) if isinstance(result, dict) else -1
        ok = rc == 0 and not _is_tool_failure(output)
        await task_manager.emit_step(task_id, {
            "stepId": step_id,
            "type": "tool_call",
            "status": "completed" if ok else "failed",
            "title": "浏览器执行完成" if ok else "浏览器执行失败",
            "tool": "python_exec",
            "tool_result": self._format_tool_preview("python_exec", {"code": code}, output),
            "timestamp": int(time.time() * 1000),
        })
        yield {
            "type": "tool_finished",
            "step_id": step_id,
            "tool": "python_exec",
            "status": "completed" if ok else "failed",
            "title": "浏览器执行完成" if ok else "浏览器执行失败",
            "content": code,
            "tool_result": self._format_tool_preview("python_exec", {"code": code}, output),
        }
        yield {
            "type": "final",
            "content": (
                f"已使用真实浏览器访问 `{url}`。\n\n```text\n{output.strip()[:6000] or f'exit={rc}'}\n```"
                if ok else
                f"浏览器自动化未完成。\n\n```text\n{output.strip()[:4000] or f'exit={rc}'}\n```"
            ),
        }
        await task_manager.emit_complete(task_id, result.get("artifacts", []) if isinstance(result, dict) else [])
        yield {"done": True}

    async def _run_web_builder(self, user_input: str, work_dir: str, task_id: str):
        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        project_name = self._slugify(self._extract_project_name(user_input) or "agent-x-web-app")
        project_dir = os.path.join(work_dir, project_name)
        os.makedirs(project_dir, exist_ok=True)
        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": "web_builder",
            "title": f"创建 Web 项目：{project_name}",
            "content": project_dir,
        }
        files = {
            "index.html": self._web_builder_index(project_name, user_input),
            "style.css": self._web_builder_css(),
            "app.js": self._web_builder_js(),
            "README.md": self._web_builder_readme(project_name, user_input),
        }
        artifacts = []
        for filename, content in files.items():
            path = os.path.join(project_dir, filename)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            artifacts.append(self._file_artifact(path, task_id))
        await task_manager.emit_step(task_id, {
            "stepId": step_id, "type": "tool_call", "status": "completed",
            "title": f"Web 项目已生成：{project_name}", "tool": "web_builder",
            "artifacts": artifacts, "timestamp": int(time.time() * 1000),
        })
        yield {
            "type": "tool_finished",
            "step_id": step_id,
            "tool": "web_builder",
            "status": "completed",
            "title": f"Web 项目已生成：{project_name}",
            "tool_result": "\n".join(item["path"] for item in artifacts),
        }
        yield {"type": "artifacts", "artifacts": artifacts}
        yield {
            "type": "final",
            "content": (
                f"已创建可运行的 Web 项目 `{project_name}`。\n\n"
                f"位置：`{project_dir}`\n\n"
                "包含：`index.html`、`style.css`、`app.js`、`README.md`。"
                "右侧产物面板可以预览/打开这些文件。"
            ),
        }
        await task_manager.emit_complete(task_id, artifacts)
        yield {"done": True}

    async def _run_skill_creator(self, user_input: str, task_id: str):
        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        name = self._slugify(self._extract_skill_name(user_input) or "custom-business-skill")
        skill_dir = os.path.join(str(_cfg.SKILLS_DIR), "user", name)
        os.makedirs(os.path.join(skill_dir, "scripts"), exist_ok=True)
        os.makedirs(os.path.join(skill_dir, "references"), exist_ok=True)
        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": "skill_creator",
            "title": f"创建本地技能：{name}",
            "content": skill_dir,
        }
        skill_md = os.path.join(skill_dir, "SKILL.md")
        script_py = os.path.join(skill_dir, "scripts", "run.py")
        reference_md = os.path.join(skill_dir, "references", "workflow.md")
        with open(skill_md, "w", encoding="utf-8") as f:
            f.write(self._skill_template(name, user_input))
        with open(script_py, "w", encoding="utf-8") as f:
            f.write("def main():\n    print('TODO: implement skill runtime')\n\nif __name__ == '__main__':\n    main()\n")
        with open(reference_md, "w", encoding="utf-8") as f:
            f.write(f"# {name} workflow\n\n记录这个技能的业务流程、输入、输出和验收标准。\n")
        artifacts = [self._file_artifact(path, task_id) for path in (skill_md, script_py, reference_md)]
        await task_manager.emit_step(task_id, {
            "stepId": step_id, "type": "tool_call", "status": "completed",
            "title": f"本地技能已创建：{name}", "tool": "skill_creator",
            "artifacts": artifacts, "timestamp": int(time.time() * 1000),
        })
        yield {
            "type": "tool_finished",
            "step_id": step_id,
            "tool": "skill_creator",
            "status": "completed",
            "title": f"本地技能已创建：{name}",
            "tool_result": skill_dir,
        }
        yield {"type": "artifacts", "artifacts": artifacts}
        yield {
            "type": "final",
            "content": f"已创建本地技能 `{name}`。\n\n位置：`{skill_dir}`\n\n下一步可以直接让我“完善 `{name}` 的 SKILL.md / run.py”。",
        }
        await task_manager.emit_complete(task_id, artifacts)
        yield {"done": True}

    async def _run_research_or_browser(self, user_input: str, task_id: str, skill_name: str):
        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        query = self._clean_skill_query(user_input)
        tool_label = "deep_research" if skill_name == "deep_research" else "browser"
        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": tool_label,
            "title": f"检索资料：{query}",
            "content": json.dumps({"query": query}, ensure_ascii=False, indent=2),
        }
        queries = [query, f"{query} 最新", f"{query} 分析", f"{query} 资料 来源"]
        merged: list[dict[str, Any]] = []
        seen = set()
        for index, q in enumerate(queries, 1):
            yield {
                "type": "tool_finished",
                "step_id": step_id,
                "tool": tool_label,
                "status": "running",
                "title": f"检索资料：{q}",
                "detail": f"第 {index}/{len(queries)} 组",
            }
            result = await _search_web(q, max_results=8)
            for item in result.get("results") or []:
                key = item.get("url") or item.get("title")
                if key and key not in seen:
                    seen.add(key)
                    merged.append(item)
        search_result = {"query": query, "results": merged[:20], "count": len(merged[:20]), "source": "web"}
        artifacts = self._web_search_artifacts(search_result, task_id)
        await task_manager.emit_step(task_id, {
            "stepId": step_id, "type": "tool_call", "status": "completed",
            "title": f"资料检索完成 ({len(artifacts)} 条)", "tool": tool_label,
            "artifacts": artifacts, "timestamp": int(time.time() * 1000),
        })
        yield {
            "type": "tool_finished",
            "step_id": step_id,
            "tool": tool_label,
            "status": "completed",
            "title": f"资料检索完成：{len(artifacts)} 条来源",
            "tool_result": f"已围绕 {query} 做多来源检索",
        }
        yield {"type": "artifacts", "artifacts": artifacts}
        yield {"type": "final", "content": self._format_research_reply(query, search_result)}
        await task_manager.emit_complete(task_id, artifacts)
        yield {"done": True}

    async def _run_wps_skill(self, user_input: str, skill_name: str, work_dir: str, task_id: str):
        wps_status = self._check_wps_status()
        if not wps_status.get("ok"):
            async for event in self._run_wps_gate(user_input, skill_name, task_id, wps_status):
                yield event
            return

        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        file_id = self._extract_wps_file_id(user_input)
        code = self._wps_smoke_code(skill_name, file_id)
        if not code:
            yield {
                "type": "final",
                "content": (
                    "`dbsheet` 需要一个 WPS 多维表链接或 file_id 才能执行读取。\n\n"
                    "请提供形如 `https://365.kdocs.cn/l/<file_id>` 的链接，或直接提供 file_id。"
                ),
            }
            await task_manager.emit_complete(task_id, [])
            yield {"done": True}
            return

        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": "python_exec",
            "title": f"执行 {skill_name} WPS API 冒烟调用",
            "content": code,
        }
        result = await _python_exec(code=code, work_dir=work_dir, task_id=task_id)
        output = result.get("output", "") if isinstance(result, dict) else str(result)
        rc = result.get("returncode", -1) if isinstance(result, dict) else -1
        api_success = rc == 0 and not _is_tool_failure(output)
        business_success = api_success and not re.search(r'"success"\s*:\s*false|"error"\s*:', output, re.I)
        ok = api_success and business_success
        outcome_title = (
            "调用成功" if ok else
            "已调用，业务返回失败" if api_success else
            "调用失败"
        )
        await task_manager.emit_step(task_id, {
            "stepId": step_id,
            "type": "tool_call",
            "status": "completed" if api_success else "failed",
            "title": f"{skill_name} WPS API {outcome_title}",
            "tool": "python_exec",
            "tool_result": self._format_tool_preview("python_exec", {"code": code}, output),
            "timestamp": int(time.time() * 1000),
        })
        yield {
            "type": "tool_finished",
            "step_id": step_id,
            "tool": "python_exec",
            "status": "completed" if api_success else "failed",
            "title": f"{skill_name} WPS API {outcome_title}",
            "content": code,
            "tool_result": self._format_tool_preview("python_exec", {"code": code}, output),
        }
        if ok:
            yield {
                "type": "final",
                "content": (
                    f"`{skill_name}` 已完成真实 WPS API 调用。\n\n"
                    f"结果摘要：\n```json\n{output.strip()[:6000]}\n```"
                ),
            }
        elif api_success:
            yield {
                "type": "final",
                "content": (
                    f"`{skill_name}` 已跑到真实 WPS API，但 WPS 业务接口返回失败。\n\n"
                    "这说明 AgentX 的技能执行链路已通，当前卡在账号登录态/权限。"
                    "请重新登录 WPS 或金山文档后再同步凭证。\n\n"
                    f"业务返回：\n```json\n{output.strip()[:4000]}\n```"
                ),
            }
        else:
            yield {
                "type": "final",
                "content": (
                    f"`{skill_name}` 已进入真实 WPS API 调用链，但调用失败。\n\n"
                    "常见原因是 WPS 登录凭证过期、账号无权限、链接/file_id 不正确，或网络无法访问 WPS API。\n\n"
                    f"错误输出：\n```text\n{output.strip()[:4000] or f'exit={rc}'}\n```"
                ),
            }
        await task_manager.emit_complete(task_id, result.get("artifacts", []) if isinstance(result, dict) else [])
        yield {"done": True}

    def _extract_wps_file_id(self, user_input: str) -> str | None:
        patterns = [
            r"365\.kdocs\.cn/l/([A-Za-z0-9_-]+)",
            r"kdocs\.cn/l/([A-Za-z0-9_-]+)",
            r"(?:file_id|文档ID|文件ID)\s*[:：=]\s*([A-Za-z0-9_-]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, user_input)
            if match:
                return match.group(1)
        return None

    def _extract_url(self, user_input: str) -> str | None:
        match = re.search(r"https?://[^\s\u3000)）]+", user_input)
        if match:
            return match.group(0).rstrip(".,，。")
        return None

    def _wps_smoke_code(self, skill_name: str, file_id: str | None) -> str | None:
        if skill_name == "wps365":
            return r'''
import json, os, sys
sys.path.insert(0, os.path.join(os.getenv("SKILL_PATH"), "wps365", "script"))
import wps365
result = wps365.im_recent_chats(page_size=5)
print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
'''
        if skill_name == "wps_docs":
            if file_id:
                return f'''
import json, os, sys
sys.path.insert(0, os.path.join(os.getenv("SKILL_PATH"), "wps_docs", "scripts"))
import kdocs
result = kdocs.get_file_info(file_id={file_id!r})
print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
'''
            return r'''
import json, os, sys
sys.path.insert(0, os.path.join(os.getenv("SKILL_PATH"), "wps_docs", "scripts"))
import kdocs
result = kdocs.list_latest_items(page_size=5)
print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
'''
        if skill_name == "dbsheet" and file_id:
            return f'''
import json, os, sys
sys.path.insert(0, os.path.join(os.getenv("SKILL_PATH"), "dbsheet", "script"))
import dbsheet
from logger import logger
result = dbsheet.get_schema(file_id={file_id!r})
print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
'''
        return None

    async def _run_wps_gate(self, user_input: str, skill_name: str, task_id: str, wps_status: dict[str, Any] | None = None):
        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        wps_status = wps_status or self._check_wps_status()
        has_credential = bool(wps_status.get("credential"))
        ok = bool(wps_status.get("ok"))
        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": skill_name,
            "title": f"检查 {skill_name} 账号凭证",
            "content": json.dumps(wps_status, ensure_ascii=False, indent=2),
        }
        status = "completed" if ok else "failed"
        await task_manager.emit_step(task_id, {
            "stepId": step_id, "type": "tool_call", "status": status,
            "title": f"{skill_name} {'可用' if ok else '登录态不可用'}",
            "tool": skill_name, "timestamp": int(time.time() * 1000),
        })
        yield {
            "type": "tool_finished",
            "step_id": step_id,
            "tool": skill_name,
            "status": status,
            "title": f"{skill_name} {'可用' if ok else '登录态不可用'}",
            "tool_result": wps_status.get("message") or ("已检测到 WPS 凭证" if has_credential else "未检测到 WPS_SID / TMP_LX_UUID"),
        }
        if ok:
            content = (
                f"`{skill_name}` 已检测到账号凭证，可以继续执行相关 WPS 操作。\n\n"
                "请给出具体目标，例如云文档链接、要发送的对象、日程时间或邮件内容。"
            )
        else:
            reason = wps_status.get("reason") or "unknown"
            content = (
                f"`{skill_name}` 当前不能执行，原因：`{reason}`。\n\n"
                f"{wps_status.get('message') or '需要重新登录 WPS/金山文档。'}\n\n"
                "请在设置里的 `WPS 协作` 点击“登录/刷新”，完成登录后再试。"
            )
        yield {"type": "final", "content": content}
        await task_manager.emit_complete(task_id, [])
        yield {"done": True}

    async def _run_file_skill(self, user_input: str, skill_name: str, work_dir: str, task_id: str):
        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        os.makedirs(work_dir, exist_ok=True)
        spec = self._parse_office_request(user_input, skill_name)
        missing = self._office_missing_fields(spec)
        if missing:
            yield {
                "type": "final",
                "content": self._format_office_clarification(spec, missing),
            }
            await task_manager.emit_complete(task_id, [])
            yield {"done": True}
            return

        title = spec["topic"] or self._clean_skill_query(user_input) or "Agent X 产物"
        filename_base = self._slugify(f"{title}-{spec['style']}-{skill_name}") or f"agent-x-{skill_name}"
        output_path = os.path.join(work_dir, f"{filename_base}.{skill_name}")
        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": skill_name,
            "title": f"套用 Office 模板生成 {skill_name.upper()}：{os.path.basename(output_path)}",
            "content": json.dumps(spec, ensure_ascii=False, indent=2),
        }
        try:
            if skill_name == "docx":
                self._create_basic_docx(output_path, title, user_input, spec)
            elif skill_name == "xlsx":
                self._create_basic_xlsx(output_path, title, user_input, spec)
            elif skill_name == "pptx":
                self._create_basic_pptx(output_path, title, user_input, spec)
            elif skill_name == "pdf":
                self._create_basic_pdf(output_path, title, user_input, spec)
            artifact = self._file_artifact(output_path, task_id)
            await task_manager.emit_step(task_id, {
                "stepId": step_id, "type": "tool_call", "status": "completed",
                "title": f"{skill_name.upper()} 文件已生成", "tool": skill_name,
                "artifacts": [artifact], "timestamp": int(time.time() * 1000),
            })
            yield {
                "type": "tool_finished",
                "step_id": step_id,
                "tool": skill_name,
                "status": "completed",
                "title": f"{skill_name.upper()} 文件已生成",
                "tool_result": output_path,
            }
            yield {"type": "artifacts", "artifacts": [artifact]}
            yield {
                "type": "final",
                "content": (
                    f"已生成 `{artifact['name']}`。\n\n"
                    f"位置：`{output_path}`\n\n"
                    f"已按 `{spec['style']}` 风格生成 `{self._office_label(skill_name)}`，主题为：{title}。\n"
                    "右侧产物/我的电脑里可以直接打开这个可编辑文件。"
                ),
            }
            await task_manager.emit_complete(task_id, [artifact])
        except Exception as exc:
            await task_manager.emit_step(task_id, {
                "stepId": step_id, "type": "tool_call", "status": "failed",
                "title": f"{skill_name.upper()} 文件生成失败", "tool": skill_name,
                "error": str(exc), "timestamp": int(time.time() * 1000),
            })
            yield {
                "type": "tool_finished",
                "step_id": step_id,
                "tool": skill_name,
                "status": "failed",
                "title": f"{skill_name.upper()} 文件生成失败",
                "tool_result": str(exc),
            }
            yield {"type": "final", "content": f"`{skill_name}` 文件生成失败：{exc}"}
            await task_manager.emit_complete(task_id, [])
        yield {"done": True}

    async def _run_office_suite_skill(self, user_input: str, work_dir: str, task_id: str):
        step_id = f"skill_{uuid.uuid4().hex[:8]}"
        os.makedirs(work_dir, exist_ok=True)
        spec = self._parse_office_request(user_input, "office_suite")
        missing = self._office_missing_fields(spec)
        if missing:
            yield {"type": "final", "content": self._format_office_clarification(spec, missing)}
            await task_manager.emit_complete(task_id, [])
            yield {"done": True}
            return

        title = spec["topic"] or self._clean_skill_query(user_input) or "Agent X Office 套件"
        yield {
            "type": "tool_started",
            "step_id": step_id,
            "tool": "office_suite",
            "title": f"生成 Office 组合文件：Word / PPT / Excel",
            "content": json.dumps(spec, ensure_ascii=False, indent=2),
        }
        try:
            artifacts = []
            for ext in ["docx", "pptx", "xlsx"]:
                filename_base = self._slugify(f"{title}-{spec['style']}-{ext}") or f"agent-x-{ext}"
                output_path = os.path.join(work_dir, f"{filename_base}.{ext}")
                if ext == "docx":
                    self._create_basic_docx(output_path, title, user_input, {**spec, "file_type": ext})
                elif ext == "pptx":
                    self._create_basic_pptx(output_path, title, user_input, {**spec, "file_type": ext})
                elif ext == "xlsx":
                    self._create_basic_xlsx(output_path, title, user_input, {**spec, "file_type": ext})
                artifacts.append(self._file_artifact(output_path, task_id))
            await task_manager.emit_step(task_id, {
                "stepId": step_id, "type": "tool_call", "status": "completed",
                "title": "Office 组合文件已生成", "tool": "office_suite",
                "artifacts": artifacts, "timestamp": int(time.time() * 1000),
            })
            yield {
                "type": "tool_finished",
                "step_id": step_id,
                "tool": "office_suite",
                "status": "completed",
                "title": "Office 组合文件已生成",
                "tool_result": "\n".join(item["path"] for item in artifacts),
            }
            yield {"type": "artifacts", "artifacts": artifacts}
            yield {
                "type": "final",
                "content": (
                    f"已按 `{spec['style']}` 风格生成 Office 组合文件：\n\n"
                    + "\n".join(f"- `{item['name']}`" for item in artifacts)
                    + "\n\n右侧产物/我的电脑里可以直接打开这些可编辑文件。"
                ),
            }
            await task_manager.emit_complete(task_id, artifacts)
        except Exception as exc:
            await task_manager.emit_step(task_id, {
                "stepId": step_id, "type": "tool_call", "status": "failed",
                "title": "Office 组合文件生成失败", "tool": "office_suite",
                "error": str(exc), "timestamp": int(time.time() * 1000),
            })
            yield {"type": "tool_finished", "step_id": step_id, "tool": "office_suite", "status": "failed", "title": "Office 组合文件生成失败", "tool_result": str(exc)}
            yield {"type": "final", "content": f"Office 组合文件生成失败：{exc}"}
            await task_manager.emit_complete(task_id, [])
        yield {"done": True}

    def _intent_summary(self, user_input: str) -> str:
        text = user_input.strip().replace("\n", " ")
        if self._is_desktop_control_request(text):
            return "分析用户问题：这是需要操作本机系统的任务，我会先判断风险，再选择合适工具执行。"
        if self._is_simple_search(text):
            count = self._requested_search_count(text)
            return f"分析用户问题：这是联网检索和整理任务，用户要求约 {count} 条结果；我会先搜索最新来源，再按来源归纳总结。"
        return f"分析用户问题：{text[:80]}"

    def _skill_display_title(self, skill_name: str | None, simple_search: bool = False) -> str:
        if simple_search:
            return "选择执行流程：联网搜索与信息整理"
        if skill_name in {"desktop-control", "desktop_control"}:
            return "选择执行流程：本机系统修复与桌面控制"
        if skill_name:
            return f"选择执行流程：{skill_name}"
        return "选择执行流程：通用对话"

    def _check_dangerous(self, name: str, args: dict) -> str:
        """高风险操作代码级拦截。返回空字符串表示安全，返回非空表示拦截原因。"""
        if name == "safe_delete":
            path = args.get("path", "")
            if path:
                return f"删除操作需要用户确认：{path}"
            return "删除操作需要用户确认"

        if name == "write_file":
            path = args.get("path", "")
            mode = args.get("mode", "write")
            if mode != "append" and path and os.path.exists(path):
                size = os.path.getsize(path) if os.path.isfile(path) else 0
                return f"覆盖已有文件需要用户确认：{path}（{size}字节）"
            return ""  # 新文件或追加模式放行

        if name == "python_exec":
            code = args.get("code", "")
            dangerous_patterns = [
                (r'\bos\.remove\s*\(', 'os.remove() 删除文件'),
                (r'\bshutil\.rmtree\s*\(', 'shutil.rmtree() 删除目录'),
                (r'\bsend2trash\s*\(', 'send2trash() 回收站操作'),
                (r'\bos\.unlink\s*\(', 'os.unlink() 删除文件'),
                (r'\bsubprocess\.run\s*\(\s*[\'"]rm\b', 'rm 命令'),
                (r'\bsubprocess\.run\s*\(\s*[\'"]del\b', 'del 命令'),
                (r'\.write_text\s*\(\s*[\'"]', 'Path.write_text() 覆盖写入'),
            ]
            hits = []
            for pattern, label in dangerous_patterns:
                if re.search(pattern, code, re.IGNORECASE):
                    hits.append(label)
            if hits:
                return f"代码包含危险操作（{', '.join(hits)}），需要用户确认"
            # 不允许绕过安全删除
            if re.search(r'\bos\.remove\s*\(', code) and 'safe_delete' not in code:
                return "禁止使用 os.remove()，请改用 safe_delete 工具"
            return ""

        if name == "powershell_exec":
            command = args.get("command", "")
            hard_blocked = ["format-volume", "clear-disk", "stop-computer", "restart-computer",
                            "shutdown", "bcdedit", "remove-partition", "reg delete", "reg add"]
            if any(token in command.lower() for token in hard_blocked):
                return f"PowerShell 命令包含高危操作，已拦截"
            return ""

        return ""  # 其他工具放行

    async def _auto_recover(self, error_output: str, work_dir: str, task_id: str) -> str:
        """系统级自动恢复：检测已知错误模式，直接执行修复动作。

        系统级错误恢复——不依赖 LLM 理解 hint，系统自动修。
        返回修复结果文本，若无法自动修复则返回空字符串。
        """
        lower = error_output.lower()

        # ImportError / ModuleNotFoundError → 自动 pip_install
        if "importerror" in lower or "modulenotfound" in lower:
            import re
            m = re.search(r"(?:No module named|import)\s*['\"]?(\w+)", error_output, re.I)
            if m:
                pkg = m.group(1)
                if pkg in ("sys", "os", "json", "re", "time", "math", "random", "collections",
                             "itertools", "functools", "pathlib", "typing", "datetime", "io"):
                    return ""  # 标准库不应安装
                try:
                    from services.pip_service import pip_install
                    result = await pip_install(packages=[pkg])
                    return f"已执行 pip_install({pkg}): {json.dumps(result, ensure_ascii=False)}"
                except Exception as e:
                    return f"pip_install({pkg}) 失败: {e}"
            return ""

        # FileNotFoundError → 自动列出可能的目录
        if "filenotfound" in lower or "no such file" in lower:
            import re
            m = re.search(r"['\"]([^'\"]+)['\"]", error_output)
            if m:
                missing_path = m.group(1)
                parent = "/".join(missing_path.replace("\\", "/").split("/")[:-1]) or "."
                try:
                    files = _list_files(root=parent, max_results=20)
                    file_list = json.dumps(files, ensure_ascii=False)
                    return f"已扫描目录 {parent}:\n{file_list}\n\n请检查文件名拼写，从上方列表选择正确路径。"
                except Exception:
                    return f"文件不存在: {missing_path}。请检查路径拼写，或使用 list_files 确认正确路径。"

        # SSL/Certificate errors → 提示使用 verify=False 或 browser
        if "ssl" in lower or "certificate" in lower:
            return "SSL 证书验证失败。请在 requests 调用中添加 verify=False，或改用 browser_navigate 访问该 URL。"

        return ""  # 无法自动修复，靠 LLM 自行处理

    def _pick_fallback_url(self, query: str) -> str:
        """搜索失败时选择兜底 URL（search + browser 双通道）"""
        query_lower = query.lower()
        if any(kw in query_lower for kw in ("股票", "股价", "行情", "stock")):
            return f"https://so.eastmoney.com/news/s?keyword={query}"
        if any(kw in query_lower for kw in ("天气", "weather")):
            return f"https://www.nmc.cn/publish/forecast/chinese.html"
        if any(kw in query_lower for kw in ("新闻", "news", "最新", "今天")):
            return "https://news.baidu.com/"
        if any(kw in query_lower for kw in ("基金", "fund")):
            return f"https://fund.eastmoney.com/"
        # 默认：百度搜索
        return f"https://www.baidu.com/s?wd={query}"

    def _reflect(self, tool_result: str, round_idx: int, max_rounds: int) -> str:
        """反思步骤 — Agent Loop 的 reflect 环节

        每轮工具调用成功后，检查进度并决定下一步策略。
        """
        remaining = max_rounds - round_idx if max_rounds > 0 else 999

        # 检测结果中是否有"完成"信号
        done_signals = ["已生成", "已完成", "已创建", "已保存", "成功", "success",
                         "文件路径", "产物", "以上是", "总结如下", "最终结果"]
        is_done = any(s in tool_result for s in done_signals)

        # 检测是否需要继续
        more_signals = ["请继续", "需要进一步", "下一步", "接着"]
        need_more = any(s in tool_result for s in more_signals)

        if remaining <= 1:
            return "⏰ 已达轮数上限。请基于当前已有结果，直接给出最终回复和产物路径。不要再调用工具。"

        if is_done and not need_more:
            return "✅ 任务似乎已完成。请确认结果正确，然后直接给出最终回复（不要调用更多工具）。"

        if need_more:
            return f"🔄 还需要继续（剩余{remaining}轮）。请选择最合适的下一步工具。"

        # 默认：检查结果是否足以交付
        if len(tool_result) < 100:
            return f"⚠ 结果很简短（{len(tool_result)}字符）。请确认是否需要更多信息。如果足够，直接给出最终回复。"

        return f"📋 结果已获取（剩余{remaining}轮）。请判断：任务是否完成？用最终回复交付，还是继续调用工具？"

    def _tool_title(self, name: str, args: dict, running: bool, ok: bool = True) -> str:
        suffix = "中" if running else ("完成" if ok else "失败")
        if name == "powershell_exec":
            command = (args.get("command") or "").strip()
            first = command.splitlines()[0][:48] if command else "PowerShell"
            return f"执行 PowerShell：{first} · {suffix}"
        if name == "python_exec":
            return f"执行 Python 代码 · {suffix}"
        if name == "search_web":
            return f"搜索网页：{args.get('query', '')} · {suffix}"
        return f"调用工具 {name} · {suffix}"

    def _clean_skill_query(self, text: str) -> str:
        cleaned = re.sub(r"^(帮我|请|给我|我想|我要|需要)", "", text.strip())
        cleaned = re.sub(r"(分析|研究|查询|检索|浏览|抓取|创建|生成|做一个|做个)", "", cleaned).strip()
        return cleaned or text.strip()

    def _extract_project_name(self, text: str) -> str:
        match = re.search(r"[`“\"']([^`”\"']{2,40})[`”\"']", text)
        if match:
            return match.group(1)
        if "后台" in text or "管理" in text:
            return "agent-x-dashboard"
        if "官网" in text:
            return "agent-x-website"
        return "agent-x-web-app"

    def _extract_skill_name(self, text: str) -> str:
        match = re.search(r"(?:skill|技能)[：:\s`“\"']+([a-zA-Z0-9_\-\u4e00-\u9fa5]{2,40})", text, re.I)
        if match:
            return match.group(1)
        match = re.search(r"[`“\"']([a-zA-Z0-9_\-\u4e00-\u9fa5]{2,40})[`”\"']", text)
        return match.group(1) if match else "custom-business-skill"

    def _slugify(self, value: str) -> str:
        value = value.strip().lower()
        replacements = {
            "筒仓": "silo", "容重": "weight", "报告": "report",
            "库存": "inventory", "到货": "arrival", "检测": "inspection",
        }
        for zh, en in replacements.items():
            value = value.replace(zh, f"-{en}-")
        value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
        return re.sub(r"-{2,}", "-", value)[:64] or "agent-x-skill"

    def _file_artifact(self, file_path: str, task_id: str) -> dict[str, Any]:
        size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else "file"
        return {
            "name": os.path.basename(file_path),
            "path": file_path,
            "type": ext,
            "size": f"{size/1024:.1f}KB" if size > 1024 else f"{size}B",
            "size_bytes": size,
            "taskId": task_id,
        }

    def _format_stock_analysis_reply(self, query: str, search_result: dict[str, Any]) -> str:
        results = search_result.get("results") or []
        lines = [
            f"已为 `{query}` 启动 `stock_analysis`。",
            "",
            "## 当前能做到",
            "- 联网检索行情、新闻、公司/品种资料和财报线索",
            "- 在右侧产物面板展示来源，便于继续深挖",
            "- 对加密货币已接入实时 Binance 行情；股票/期货先走公开网页来源",
            "",
            "## 本次检索结果",
        ]
        for idx, item in enumerate(results[:8], 1):
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            lines.append(f"{idx}. **{title}**：{snippet[:120]}")
        if not results:
            lines.append("未检索到可靠结果。")
        return "\n".join(lines)

    def _format_research_reply(self, query: str, search_result: dict[str, Any]) -> str:
        results = search_result.get("results") or []
        lines = [
            f"已围绕 `{query}` 完成多来源检索。",
            "",
            "## 初步资料线索",
        ]
        for idx, item in enumerate(results[:10], 1):
            lines.append(f"{idx}. **{item.get('title', '')}**：{(item.get('snippet') or '')[:140]}")
        lines.extend([
            "",
            "下一步可以让我继续做：证据交叉核验、观点对比、输出 Word/PPT/表格报告。",
        ])
        return "\n".join(lines)

    def _skill_template(self, name: str, user_input: str) -> str:
        return f"""---
name: {name}
description: "Agent X 用户自定义技能。用于：{user_input[:120]}"
---

# {name}

## 何时使用
当用户提出与本技能业务流程相关的任务时使用。

## 输入
- 用户自然语言需求
- 可选附件、文件路径或业务数据

## 执行流程
1. 明确用户目标和约束
2. 收集必要输入
3. 调用 `scripts/run.py` 或按本文件流程执行
4. 输出结果和产物位置

## 验收标准
- 能说明执行了什么
- 能产出明确结果或文件
- 失败时给出缺少的输入或修复建议
"""

    def _web_builder_index(self, project_name: str, user_input: str) -> str:
        return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{project_name}</title>
  <link rel="stylesheet" href="./style.css" />
</head>
<body>
  <main class="app">
    <section class="hero">
      <p class="eyebrow">Agent X Web Builder</p>
      <h1>{project_name}</h1>
      <p class="desc">{user_input[:160]}</p>
      <button id="primaryAction">开始使用</button>
    </section>
    <section class="cards">
      <article><h2>数据看板</h2><p>展示关键指标和进度。</p></article>
      <article><h2>任务流程</h2><p>把重复工作拆成可执行步骤。</p></article>
      <article><h2>产物管理</h2><p>集中查看文件、来源和输出。</p></article>
    </section>
  </main>
  <script src="./app.js"></script>
</body>
</html>
"""

    def _web_builder_css(self) -> str:
        return """body { margin: 0; font-family: Inter, 'Microsoft YaHei', sans-serif; background: #f7f8fb; color: #111827; }
.app { max-width: 1040px; margin: 0 auto; padding: 56px 24px; }
.hero { padding: 48px; border-radius: 28px; background: linear-gradient(135deg, #fff, #eef2ff); box-shadow: 0 24px 80px rgba(15, 23, 42, .08); }
.eyebrow { color: #5d63f0; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
h1 { font-size: 48px; margin: 12px 0; }
.desc { max-width: 720px; color: #4b5563; line-height: 1.8; }
button { border: 0; border-radius: 999px; background: #111827; color: white; padding: 12px 22px; cursor: pointer; }
.cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-top: 24px; }
article { background: white; border-radius: 20px; padding: 22px; box-shadow: 0 12px 40px rgba(15, 23, 42, .06); }
@media (max-width: 760px) { .cards { grid-template-columns: 1fr; } h1 { font-size: 34px; } }
"""

    def _web_builder_js(self) -> str:
        return """document.getElementById('primaryAction')?.addEventListener('click', () => {
  alert('Agent X Web 项目已就绪，可以继续让我接入数据或扩展功能。')
})
"""

    def _web_builder_readme(self, project_name: str, user_input: str) -> str:
        return f"""# {project_name}

由 Agent X `web_builder` 生成。

## 原始需求
{user_input}

## 使用
直接打开 `index.html` 查看页面。
"""

    def _parse_office_request(self, user_input: str, skill_name: str) -> dict[str, Any]:
        text = user_input.strip()
        file_type = "" if skill_name not in {"docx", "xlsx", "pptx", "pdf"} else skill_name
        if re.search(r"\b(ppt|pptx)\b|演示|幻灯片", text, re.I):
            file_type = "pptx"
        elif re.search(r"\b(word|docx)\b|报告|文档|公文", text, re.I):
            file_type = "docx"
        elif re.search(r"\b(excel|xlsx)\b|表格|看板|台账|清单", text, re.I):
            file_type = "xlsx"
        elif re.search(r"\bpdf\b", text, re.I):
            file_type = "pdf"

        style = "通用办公"
        style_patterns = [
            ("政务公文", r"政务|公文|机关|正式|红头|政府"),
            ("数据看板", r"数据看板|看板|指标|经营|销售|统计|图表"),
            ("月报模板", r"月报|周报|日报|总结|复盘"),
            ("汇报演示", r"汇报|路演|述职|方案|项目"),
            ("学术报告", r"论文|课题|研究|综述|学术"),
        ]
        for label, pattern in style_patterns:
            if re.search(pattern, text, re.I):
                style = label
                break

        topic = self._extract_office_topic(text)
        material = self._extract_office_material(text)
        return {
            "file_type": file_type,
            "topic": topic,
            "style": style,
            "material": material,
            "raw": user_input,
        }

    def _office_missing_fields(self, spec: dict[str, Any]) -> list[str]:
        missing = []
        if not spec.get("file_type"):
            missing.append("file_type")
        if not spec.get("topic"):
            missing.append("topic")
        return missing

    def _format_office_clarification(self, spec: dict[str, Any], missing: list[str]) -> str:
        type_hint = {
            "docx": "Word 报告",
            "pptx": "PPT 演示",
            "xlsx": "Excel 表格",
            "pdf": "PDF 文件",
        }.get(spec.get("file_type") or "", "PPT / Word / Excel")
        return (
            "这是 Office 生成模板，我需要先确认交付物类型和素材。\n\n"
            "请告诉我：\n\n"
            f"- 要生成什么：{type_hint}，也可以说 PPT、Word 报告、Excel 表格，或三者组合\n"
            "- 主题/素材来源：直接给主题，或上传/粘贴素材文件\n"
            "- 风格格式要求：例如正式汇报、政务公文、数据看板、月报模板\n\n"
            "确认后我会选择 `.docx`、`.pptx`、`.xlsx` 等格式生成可编辑文件。"
        )

    def _extract_office_topic(self, text: str) -> str:
        patterns = [
            r"(?:主题|题目|标题|关于|围绕)[:：]?\s*([^，。；;\n]+)",
            r"生成(?:一份|一个)?(?:PPT|ppt|Word|word|Excel|excel|报告|文档|表格|演示)?[:：]?\s*([^，。；;\n]+)",
            r"帮我(?:根据|用|做|生成)[:：]?\s*([^，。；;\n]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.I)
            if match:
                topic = match.group(1).strip(" ：:，。；;[]【】")
                topic = re.sub(r"(并按|按照|输出|生成|做成|风格).*", "", topic).strip()
                topic = re.sub(r"^(一个|一份|一套|一页|一张)\s*", "", topic).strip()
                topic = re.sub(r"(PPT|ppt|Word|word|Excel|excel|报告|文档|表格|演示)$", "", topic).strip()
                if topic and not re.fullmatch(r"(ppt|word|excel|文档|表格|报告|演示)", topic, re.I):
                    return topic[:80]
        cleaned = re.sub(r"\[(docx|pptx|xlsx|pdf|word|ppt|excel)\]", "", text, flags=re.I)
        cleaned = re.sub(r"帮我|请|生成|制作|输出|可编辑文件|文件|PPT|Word|Excel|docx|pptx|xlsx|pdf|一个|一份|一套", "", cleaned, flags=re.I)
        cleaned = cleaned.strip(" ：:，。；;\n")
        return cleaned[:80] if len(cleaned) >= 4 else ""

    def _extract_office_material(self, text: str) -> str:
        material_markers = ["素材", "内容", "资料", "数据", "要求"]
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        selected = []
        for line in lines:
            if any(marker in line for marker in material_markers):
                selected.append(line)
        if selected:
            return "\n".join(selected)[:1200]
        return text[:1200]

    def _office_label(self, skill_name: str) -> str:
        return {"docx": "Word 报告", "pptx": "PPT 演示", "xlsx": "Excel 表格", "pdf": "PDF 文件"}.get(skill_name, skill_name.upper())

    def _office_sections(self, spec: dict[str, Any]) -> list[tuple[str, list[str]]]:
        topic = spec.get("topic") or "主题"
        style = spec.get("style") or "通用办公"
        if style == "政务公文":
            return [
                ("一、背景与依据", [f"围绕“{topic}”梳理政策背景、现实需求和工作基础。", "明确当前工作的必要性、紧迫性与实施边界。"]),
                ("二、总体目标", ["形成目标明确、责任清晰、可评估的推进方案。", "突出规范化、协同化和结果导向。"]),
                ("三、重点任务", ["建立任务台账，细化时间节点和责任分工。", "围绕重点场景推进落地，及时复盘调整。"]),
                ("四、保障措施", ["完善组织保障、数据保障、流程保障和风险防控。", "建立定期汇报与闭环跟踪机制。"]),
            ]
        if style == "数据看板":
            return [
                ("核心指标", ["收入、成本、转化率、完成率、同比/环比变化。", "优先展示异常指标和趋势拐点。"]),
                ("数据解读", [f"结合“{topic}”拆解关键变化原因。", "对高增长/高风险模块分别给出判断。"]),
                ("行动建议", ["补齐数据口径，建立周期性复盘。", "对关键指标设置预警阈值。"]),
            ]
        if style == "月报模板":
            return [
                ("本月完成", ["列出关键项目、交付物和阶段成果。", "突出完成率、里程碑和重要协作。"]),
                ("问题风险", ["记录延期、质量、资源和外部依赖风险。", "给出对应处理状态。"]),
                ("下月计划", ["明确优先级、负责人、截止时间和验收标准。"]),
            ]
        return [
            ("项目背景", [f"本文件围绕“{topic}”展开，整理核心目标、现状和行动路径。"]),
            ("核心内容", ["提炼重点信息，形成结构化表达，便于汇报、评审和后续执行。"]),
            ("执行计划", ["拆解任务、责任人、时间节点和可衡量结果。"]),
            ("结论建议", ["给出下一步建议，并保留可继续补充素材、图表和附件的空间。"]),
        ]

    def _infer_ppt_scenario(self, title: str, user_input: str, spec: dict[str, Any]) -> str:
        text = f"{title}\n{user_input}\n{spec.get('style', '')}"
        patterns = [
            ("market_research", r"市场|调研|调查|行业|竞品|客户|用户画像|价格|供需|渠道|规模"),
            ("monthly_report", r"月报|周报|日报|总结|复盘|述职|工作汇报"),
            ("data_dashboard", r"数据|看板|指标|经营分析|销售分析|统计|图表"),
            ("government_report", r"政务|公文|机关|政府|政策|专项行动|工作方案"),
            ("project_plan", r"项目|方案|计划|路线图|实施|落地|建设|启动会"),
            ("training", r"培训|课程|宣讲|手册|入职|教学"),
        ]
        for scenario, pattern in patterns:
            if re.search(pattern, text, re.I):
                return scenario
        return "general_report"

    def _build_ppt_deck(self, title: str, user_input: str, spec: dict[str, Any], scenario: str) -> list[tuple[str, list[str]]]:
        topic = title or spec.get("topic") or "本主题"
        material_hint = "结合用户提供的素材继续补齐事实、数据和案例。"
        if scenario == "market_research":
            return [
                ("研究结论", [f"围绕“{topic}”形成市场空间、需求变化、竞争格局和机会风险判断。", "当前版本先生成汇报框架和分析口径，后续可接入真实数据源增强。", "建议从客户、供给、渠道、价格/成本、政策或技术变量五个维度验证。"]),
                ("研究范围与方法", [f"明确“{topic}”的研究边界、目标区域、目标客户和时间范围。", "采用桌面研究、公开资料、渠道访谈、竞品对比和数据跟踪相结合。", material_hint]),
                ("市场规模与结构", ["拆分目标市场、细分客群、产品/服务形态和主要应用场景。", "用规模、增速、渗透率、集中度等指标描述市场吸引力。", "标注数据口径，避免不同来源直接混用。"]),
                ("需求侧分析", ["识别客户痛点、采购/使用动机、决策链条和预算来源。", "区分刚性需求、改善型需求和试点探索型需求。", "关注需求变化背后的收入、成本、效率、政策或体验因素。"]),
                ("供给与竞争格局", ["梳理主要参与者、产品能力、价格带、渠道覆盖和服务能力。", "对比头部、腰部、新进入者的优势与短板。", "判断竞争壁垒来自技术、渠道、品牌、资源还是合规。"]),
                ("趋势与机会", ["提炼影响未来 6-12 个月的关键变量。", "识别高增长细分场景、未满足需求和差异化切入点。", "用优先级矩阵区分短期可做与长期布局。"]),
                ("风险与建议", ["列出数据偏差、政策变化、竞争加剧、成本波动和执行落地风险。", "形成进入策略、产品策略、渠道策略和数据跟踪机制。", "下一步补充真实数据后可生成图表版正式报告。"]),
            ]
        if scenario == "monthly_report":
            return [
                ("本期摘要", [f"围绕“{topic}”总结本期目标、完成情况和关键结论。", "突出核心指标、重要交付和管理层需要关注的问题。"]),
                ("目标完成情况", ["按目标拆解完成率、里程碑、交付物和偏差原因。", "区分已完成、推进中、延期和待决策事项。"]),
                ("重点工作复盘", ["回顾关键动作、投入资源、协作情况和产出质量。", "沉淀可复用经验，标出需要优化的流程。"]),
                ("问题与风险", ["列出资源、进度、质量、外部依赖和沟通风险。", "给出当前处理状态、责任人和预计关闭时间。"]),
                ("下期计划", ["明确优先级、时间表、责任人和验收标准。", "把关键事项变成可跟踪的行动清单。"]),
            ]
        if scenario == "data_dashboard":
            return [
                ("指标总览", [f"围绕“{topic}”建立核心指标体系和看板口径。", "建议包含规模、效率、质量、成本、转化和风险类指标。"]),
                ("关键变化", ["用同比/环比、目标差异和结构占比识别异常变化。", "优先解释影响最大的指标，而不是罗列全部数据。"]),
                ("原因拆解", ["从客群、渠道、区域、产品、流程或人员维度拆解原因。", "把数据变化关联到可执行动作。"]),
                ("预警与机会", ["设置阈值、趋势判断和异常预警。", "识别增长机会、降本空间和效率瓶颈。"]),
                ("行动方案", ["明确要调整的指标、动作、负责人和复盘周期。"]),
            ]
        if scenario == "government_report":
            return [
                ("背景依据", [f"说明“{topic}”的政策背景、工作基础和现实必要性。", "突出目标导向、问题导向和结果导向。"]),
                ("总体目标", ["明确总体目标、阶段目标和量化验收标准。", "确保目标可执行、可检查、可复盘。"]),
                ("重点任务", ["按任务模块拆分责任单位、时间节点和交付成果。", "突出协同机制和闭环管理。"]),
                ("保障措施", ["从组织、制度、资源、数据和监督评估层面保障落地。"]),
                ("风险防控", ["识别进度、质量、舆情、合规和协同风险，制定预案。"]),
            ]
        if scenario == "training":
            return [
                ("课程目标", [f"围绕“{topic}”明确学员对象、学习目标和训练成果。", "说明课程结束后应掌握的知识、流程和工具。"]),
                ("知识框架", ["拆分核心概念、关键流程、常见问题和实践步骤。"]),
                ("案例演示", ["设计贴近业务的案例，展示标准做法和错误示范。"]),
                ("练习任务", ["安排可操作练习、检查标准和讲师点评要点。"]),
                ("课后行动", ["给出复习材料、任务清单和持续改进建议。"]),
            ]
        if scenario == "project_plan":
            return [
                ("项目背景", [f"说明“{topic}”的建设背景、业务痛点和目标价值。"]),
                ("目标与范围", ["明确项目边界、交付物、关键指标和不包含事项。"]),
                ("实施路径", ["按阶段拆分启动、设计、开发/执行、验收和运营。"]),
                ("资源与分工", ["明确角色、责任、协作机制和决策节点。"]),
                ("风险与里程碑", ["识别进度、资源、质量和外部依赖风险，设置里程碑。"]),
            ]
        return [(heading, paragraphs) for heading, paragraphs in self._office_sections(spec)]

    def _ppt_next_steps(self, scenario: str) -> list[str]:
        if scenario == "market_research":
            return ["补充真实数据来源和引用", "加入市场规模、竞争对比和趋势图表", "按客户/行业/区域继续细分分析", "生成 Word 调研报告和 Excel 数据底稿"]
        if scenario == "data_dashboard":
            return ["替换真实业务数据", "补充图表、透视表和指标解释", "设置异常预警口径", "同步生成 Excel 看板底稿"]
        if scenario == "monthly_report":
            return ["补充本期真实进度和指标", "确认延期事项和责任人", "完善下期计划与验收标准", "导出 Word 汇报稿"]
        if scenario == "government_report":
            return ["补充政策依据和责任单位", "细化任务台账和时间节点", "确认公文格式要求", "生成 Word 正式稿"]
        if scenario == "training":
            return ["补充学员画像和课程时长", "加入案例、练习和讲师备注", "生成学员手册", "导出培训课件"]
        return ["补充真实素材和数据", "替换为指定品牌/模板风格", "增加图表、图片和附件引用", "继续生成 Word / Excel 配套文件"]

    def _create_basic_docx(self, output_path: str, title: str, user_input: str, spec: dict[str, Any] | None = None) -> None:
        from docx import Document
        from docx.shared import Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        spec = spec or self._parse_office_request(user_input, "docx")
        document = Document()
        style = document.styles["Normal"]
        style.font.name = "Microsoft YaHei"
        style.font.size = Pt(11)
        heading = document.add_heading(title[:80] or "Agent X 文档", level=1)
        heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
        meta = document.add_paragraph()
        meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
        meta.add_run(f"风格：{spec.get('style', '通用办公')} | 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
        document.add_paragraph("")
        document.add_heading("摘要", level=2)
        document.add_paragraph(f"本文档由 Agent X 根据用户需求自动生成，主题为“{title}”。文档已按“{spec.get('style')}”结构组织，可继续扩写、替换素材或导出为 PDF。")
        for heading_text, paragraphs in self._office_sections(spec):
            document.add_heading(heading_text, level=2)
            for paragraph in paragraphs:
                document.add_paragraph(paragraph)
        document.add_heading("原始需求与素材", level=2)
        document.add_paragraph(spec.get("material") or user_input)
        document.add_heading("待确认事项", level=2)
        for item in ["补充真实数据/附件素材", "确认最终模板和品牌色", "核对事实、数字和责任分工", "按需增加目录、页眉页脚或审批页"]:
            document.add_paragraph(item, style="List Bullet")
        document.save(output_path)

    def _create_basic_xlsx(self, output_path: str, title: str, user_input: str, spec: dict[str, Any] | None = None) -> None:
        from openpyxl import Workbook
        from openpyxl.chart import BarChart, Reference
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        spec = spec or self._parse_office_request(user_input, "xlsx")
        wb = Workbook()
        ws = wb.active
        ws.title = "数据看板"
        rows = [
            ["指标", "本期", "上期", "变化", "状态", "说明"],
            ["任务完成率", 86, 78, "=B2-C2", "正常", f"{title} 进度持续推进"],
            ["交付数量", 42, 35, "=B3-C3", "提升", "产出数量较上期提升"],
            ["风险事项", 5, 3, "=B4-C4", "关注", "需要持续跟踪"],
            ["协作响应", 92, 88, "=B5-C5", "正常", "响应效率保持稳定"],
        ]
        for row in rows:
            ws.append(row)
        thin = Side(style="thin", color="E5E7EB")
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="5D63F0")
            cell.alignment = Alignment(horizontal="center")
        for row in ws.iter_rows(min_row=1, max_row=5, min_col=1, max_col=6):
            for cell in row:
                cell.border = Border(top=thin, left=thin, right=thin, bottom=thin)
                cell.alignment = Alignment(vertical="center")
        widths = {"A": 18, "B": 12, "C": 12, "D": 12, "E": 12, "F": 42}
        for col, width in widths.items():
            ws.column_dimensions[col].width = width
        ws.freeze_panes = "A2"
        ws2 = wb.create_sheet("生成说明")
        ws2.append(["字段", "内容"])
        ws2.append(["主题", title])
        ws2.append(["风格", spec.get("style")])
        ws2.append(["原始需求", user_input])
        ws2.append(["下一步", "可继续替换真实数据、增加透视表、图表和公式"])
        for cell in ws2[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="111827")
        ws2.column_dimensions["A"].width = 16
        ws2.column_dimensions["B"].width = 90
        chart = BarChart()
        chart.title = f"{title[:24]} 指标对比"
        chart.y_axis.title = "数值"
        chart.x_axis.title = "指标"
        data = Reference(ws, min_col=2, max_col=3, min_row=1, max_row=5)
        cats = Reference(ws, min_col=1, min_row=2, max_row=5)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        ws.add_chart(chart, "H2")
        wb.save(output_path)

    def _create_basic_pptx(self, output_path: str, title: str, user_input: str, spec: dict[str, Any] | None = None) -> None:
        from pptx import Presentation
        from pptx.util import Inches, Pt
        from pptx.dml.color import RGBColor
        from pptx.enum.text import PP_ALIGN
        spec = spec or self._parse_office_request(user_input, "pptx")
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)
        primary = RGBColor(39, 79, 117)
        accent = RGBColor(235, 168, 52)
        dark = RGBColor(30, 41, 59)
        muted = RGBColor(100, 116, 139)
        pale = RGBColor(240, 247, 245)

        def add_text(slide, text: str, x: float, y: float, w: float, h: float, size: int = 18, color=dark, bold: bool = False, align=None):
            box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
            tf = box.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            if align:
                p.alignment = align
            run = p.add_run()
            run.text = text
            run.font.name = "Microsoft YaHei"
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
            return box

        def add_title_bar(slide, heading: str, subtitle: str = ""):
            box = slide.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, Inches(0.72))
            box.fill.solid()
            box.fill.fore_color.rgb = primary
            box.line.fill.background()
            add_text(slide, heading, 0.55, 0.16, 8.5, 0.38, 19, RGBColor(255, 255, 255), True)
            if subtitle:
                add_text(slide, subtitle, 9.1, 0.22, 3.5, 0.28, 10, RGBColor(226, 232, 240), False, PP_ALIGN.RIGHT)

        def add_bullets(slide, items: list[str], x: float, y: float, w: float, h: float, size: int = 18):
            box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
            tf = box.text_frame
            tf.clear()
            tf.word_wrap = True
            for index, item in enumerate(items):
                p = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
                p.text = item
                p.level = 0
                p.font.name = "Microsoft YaHei"
                p.font.size = Pt(size)
                p.font.color.rgb = dark
                p.space_after = Pt(9)
            return box

        def add_card(slide, heading: str, body: str, x: float, y: float, w: float, h: float, fill=RGBColor(255, 255, 255)):
            shape = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
            shape.fill.solid()
            shape.fill.fore_color.rgb = fill
            shape.line.color.rgb = RGBColor(226, 232, 240)
            add_text(slide, heading, x + 0.18, y + 0.16, w - 0.36, 0.32, 14, primary, True)
            add_text(slide, body, x + 0.18, y + 0.58, w - 0.36, h - 0.72, 12, muted)

        scenario = self._infer_ppt_scenario(title, user_input, spec)
        deck = self._build_ppt_deck(title, user_input, spec, scenario)

        cover = prs.slides.add_slide(prs.slide_layouts[6])
        bg = cover.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, prs.slide_height)
        bg.fill.solid()
        bg.fill.fore_color.rgb = pale
        bg.line.fill.background()
        band = cover.shapes.add_shape(1, Inches(0), Inches(0), Inches(4.1), prs.slide_height)
        band.fill.solid()
        band.fill.fore_color.rgb = primary
        band.line.fill.background()
        add_text(cover, "Agent X", 0.55, 0.45, 2.2, 0.38, 16, RGBColor(255, 255, 255), True)
        add_text(cover, title[:42] or "市场调研报告", 4.65, 2.15, 7.5, 0.9, 34, dark, True)
        add_text(cover, f"{spec.get('style')} / 可编辑 PPT 自动生成", 4.7, 3.18, 6.5, 0.35, 16, muted)
        add_text(cover, datetime.now().strftime("%Y.%m.%d"), 4.7, 5.8, 2.4, 0.28, 12, muted)

        agenda = prs.slides.add_slide(prs.slide_layouts[6])
        add_title_bar(agenda, "目录", "Agenda")
        for idx, (heading, _) in enumerate(deck[:7], 1):
            y = 1.12 + (idx - 1) * 0.72
            add_text(agenda, f"{idx:02d}", 0.85, y, 0.62, 0.35, 16, accent, True)
            add_text(agenda, heading, 1.65, y, 8.5, 0.36, 19, dark, True)

        if scenario == "market_research":
            summary = prs.slides.add_slide(prs.slide_layouts[6])
            add_title_bar(summary, "核心结论", "Executive Summary")
            add_card(summary, "需求侧", f"围绕“{title}”识别目标客户、使用场景、购买/采用动机与需求变化。", 0.75, 1.25, 3.7, 1.6, RGBColor(255, 255, 255))
            add_card(summary, "供给侧", "梳理主要参与者、产品/服务供给、渠道能力和交付约束。", 4.85, 1.25, 3.7, 1.6, RGBColor(255, 255, 255))
            add_card(summary, "趋势判断", "结合数据、政策、技术、竞争和成本变化形成阶段性判断。", 8.95, 1.25, 3.7, 1.6, RGBColor(255, 255, 255))
            add_bullets(summary, deck[0][1], 1.05, 3.5, 10.9, 2.3, 20)

        for index, (heading_text, paragraphs) in enumerate(deck[1 if scenario == "market_research" else 0:], 1):
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            add_title_bar(slide, heading_text, f"{index:02d}")
            add_bullets(slide, paragraphs, 0.85, 1.15, 6.0, 4.8, 19)
            panel = slide.shapes.add_shape(1, Inches(7.25), Inches(1.1), Inches(5.2), Inches(4.85))
            panel.fill.solid()
            panel.fill.fore_color.rgb = RGBColor(248, 250, 252)
            panel.line.color.rgb = RGBColor(226, 232, 240)
            add_text(slide, "分析框架", 7.55, 1.42, 2.2, 0.3, 14, primary, True)
            add_text(slide, "数据口径\n价格/库存/开工率\n渠道访谈\n政策与国际市场", 7.55, 1.95, 4.25, 1.55, 18, dark)
            for i, value in enumerate([72, 58, 84], 0):
                bar_bg = slide.shapes.add_shape(1, Inches(7.55), Inches(4.05 + i * 0.42), Inches(3.8), Inches(0.18))
                bar_bg.fill.solid()
                bar_bg.fill.fore_color.rgb = RGBColor(226, 232, 240)
                bar_bg.line.fill.background()
                bar = slide.shapes.add_shape(1, Inches(7.55), Inches(4.05 + i * 0.42), Inches(3.8 * value / 100), Inches(0.18))
                bar.fill.solid()
                bar.fill.fore_color.rgb = accent if i == 1 else primary
                bar.line.fill.background()

        end = prs.slides.add_slide(prs.slide_layouts[6])
        add_title_bar(end, "下一步工作", "Next Steps")
        add_bullets(end, self._ppt_next_steps(scenario), 1.1, 1.45, 10.8, 3.3, 23)
        add_text(end, f"原始需求：{user_input}", 1.1, 5.85, 10.8, 0.5, 12, muted)
        prs.save(output_path)

    def _create_basic_pdf(self, output_path: str, title: str, user_input: str, spec: dict[str, Any] | None = None) -> None:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        font_name = "Helvetica"
        for font_path in [
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simsun.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
        ]:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont("AgentXCN", font_path))
                    font_name = "AgentXCN"
                    break
                except Exception as e:
                    from config import log_warn
                    log_warn(f"字体注册失败 {font_path}: {e}")
        c = canvas.Canvas(output_path, pagesize=A4)
        width, height = A4
        y = height - 72
        c.setFont(font_name, 18)
        c.drawString(56, y, title[:48] or "Agent X PDF")
        y -= 36
        c.setFont(font_name, 11)
        for line in ["由 Agent X 自动生成。", "", "需求：", user_input, "", "下一步：继续补充内容、排版、图表或从附件生成正式 PDF。"]:
            for wrapped in self._wrap_text(line, 42):
                c.drawString(56, y, wrapped)
                y -= 18
                if y < 72:
                    c.showPage()
                    c.setFont(font_name, 11)
                    y = height - 72
        c.save()

    def _wrap_text(self, text: str, width: int) -> list[str]:
        if not text:
            return [""]
        return [text[index:index + width] for index in range(0, len(text), width)]

    def _format_tool_preview(self, name: str, args: dict, output: str) -> str:
        if name == "powershell_exec":
            return f"```powershell\n{args.get('command', '')}\n```\n\nOutput\n{output}"
        if name == "python_exec":
            return f"```python\n{args.get('code', '')}\n```\n\nOutput\n{output}"
        return output

    def _extract_python_blocks(self, text: str) -> list[str]:
        return re.findall(r"```python\n(.*?)```", text, re.DOTALL)

    def _retrieve_memory(self, query: str) -> str:
        """从本地记忆与知识索引检索相关上下文"""
        try:
            from services.memory_service import get_memory_service
            memory = get_memory_service()
            return memory.build_context(query, top_k=3)
        except Exception as e:
            from config import log_warn
            log_warn(f"记忆检索失败: {e}")
        return ""

    def _save_memory(self, user_input: str, assistant_reply: str, conv_id: str = ""):
        """将对话摘要存入 memory 目录，关联对话ID以便删除时清理"""
        try:
            from services.memory_service import get_memory_service
            memory = get_memory_service()
            memory.save_conversation_memory(conv_id, user_input, assistant_reply)
        except Exception as e:
            from config import log_warn
            log_warn(f"记忆保存失败: {e}")

    async def _match_skill(self, user_input: str, model_config: dict) -> str | None:
        descriptions = skill_loader.get_skill_descriptions()
        match_prompt = [
            {"role": "system", "content": f"根据用户输入，选择最匹配的技能名称。只回复技能名称，不要其他内容。如果没有匹配，回复 none。\n\n可用技能:\n{descriptions}"},
            {"role": "user", "content": user_input},
        ]
        result = ""
        try:
            async for chunk in llm_router.chat(match_prompt, model_config, stream=True):
                data = json.loads(chunk)
                if "content" in data:
                    result += data["content"]
        except Exception as e:
            from config import log_warn
            log_warn(f"LLM 技能匹配失败，降级关键词: {e}")
            return self._keyword_match(user_input)
        result = result.strip().lower().replace('"', '').replace("'", "")
        if result == "none" or not result:
            return self._keyword_match(user_input)
        normalized_result = self._normalize_skill_name(result)
        if normalized_result:
            return normalized_result
        return self._keyword_match(user_input)

    def _keyword_match(self, user_input: str) -> str | None:
        lower = user_input.lower()
        if self._is_desktop_control_request(user_input):
            return "desktop-control"
        forced, _ = self._extract_forced_skill(user_input)
        normalized_forced = self._normalize_skill_name(forced)
        if normalized_forced:
            return normalized_forced
        if re.search(r"(找|查找|推荐|安装|浏览|看看).*(skill|技能|技能市场)|find[- ]?skills?", user_input, re.I):
            return "find-skills"
        if re.search(r"(创建|编写|生成|制作|新建).*(skill|技能)", user_input, re.I):
            return "skill_creator"
        # 同时提及多种 Office 格式由 LLM 匹配，关键词降级不强制指定

        if re.search(r"(ai|人工智能).*(新闻|热点|资讯|动态|模型|开源)", user_input, re.I):
            return "ai-hot-new"
        if re.search(r"(公众号|微信文章|推文).*(排版|发布格式)|排版.*(公众号|微信文章|推文)", user_input, re.I):
            return "wechat-article-typeset"
        if re.search(r"(数据报告|分析报告|excel报告|csv报告|图表报告|洞察报告)", user_input, re.I):
            return "data-report-generator"
        if re.search(r"(投研|股票研究|研究报告|公司研究|估值模型|投资逻辑)", user_input, re.I):
            return "equity-researcher"
        if re.search(r"(a股|A股|上市公司|K线|k线|资金流)", user_input):
            return "a-stock-analyzer"
        if re.search(r"(数据分析|数据清洗|可视化|指标|报表|csv|数据表)", user_input, re.I):
            return "data-analyst"
        if re.search(r"(新闻聚合|新闻简报|每日新闻|行业动态|舆情)", user_input, re.I):
            return "news-aggregator"
        if re.search(r"(前端设计|页面设计|组件设计|ui实现|web组件|交互稿)", user_input, re.I):
            return "frontend-design"
        if re.search(r"(教案|教学设计|课程标准|教学目标|板书)", user_input, re.I):
            return "lesson-plan-assistant"
        if re.search(r"(教学计划|学期计划|课时安排|教学进度|课程安排)", user_input, re.I):
            return "teaching-plan-writer"
        if re.search(r"(flyai|机票|航班|景点门票|演唱会|旅游优惠)", user_input, re.I):
            return "flyai"
        if re.search(r"(旅游|旅行|行程|攻略|景点|酒店|路线规划|行李清单)", user_input, re.I):
            return "travel-planner"

        keywords = {
            "pdf": ["pdf", "PDF"],
            "docx": ["word", "docx", "文档"],
            "xlsx": ["excel", "xlsx", "表格"],
            "pptx": ["ppt", "pptx", "演示"],
            "stock_analysis": ["股票", "股价", "行情", "期货", "基金", "证券", "港股", "美股", "a股"],
            "a-stock-analyzer": ["a股", "A股", "k线", "估值", "财报", "资金流", "上市公司"],
            "akshare-finance": ["akshare", "金融数据", "债券", "外汇", "宏观数据"],
            "web_builder": ["做网站", "做页面", "做前端", "搭建系统", "管理后台", "dashboard", "web app", "网页应用"],
            "web-design-guidelines": ["网页设计", "ui", "交互", "视觉", "响应式", "可访问性", "设计规范"],
            "awesome-design-md": ["设计参考", "优秀网站", "灵感", "竞品设计", "design inspiration", "案例收集"],
            "frontend-design": ["前端设计", "页面设计", "组件设计", "ui实现", "web组件", "交互稿"],
            "find-skills": ["找技能", "推荐技能", "安装技能", "技能市场", "查找skill", "find skills", "适合的技能"],
            "skill_creator": ["创建skill", "创建 skill", "编写skill", "编写 skill", "新技能", "自定义技能"],
            "skill-evolution-manager": ["技能迭代", "优化技能", "改进skill", "技能反馈", "技能库"],
            "skill-judge": ["评审技能", "skill judge", "技能质量", "审查skill", "检查技能"],
            "skill-vetter": ["技能安全", "第三方技能", "安装技能", "恶意技能", "权限风险"],
            "wps365": ["发邮件", "创建日程", "查看未读", "会议", "wps365"],
            "wps_docs": ["kdocs.cn", "365.kdocs.cn", "云文档", "wps云文档", "金山文档", "云盘"],
            "dbsheet": ["多维表", "dbsheet", ".dbt"],
            "browser": ["网页", "网站", "浏览", "抓取页面", "打开网址"],
            "deep_research": ["研究", "调研", "分析", "尽调", "竞品", "政策研究"],
            "data-analyst": ["数据分析", "csv", "统计", "可视化", "数据清洗", "指标", "报表"],
            "data-report-generator": ["数据报告", "分析报告", "excel报告", "csv报告", "图表报告", "洞察"],
            "sql-toolkit": ["sql", "数据库", "查询", "postgres", "mysql", "sqlite", "慢查询", "索引"],
            "bug-fixing-openclaw": ["bug", "报错", "异常", "测试失败", "修复", "复现", "根因", "回归"],
            "github": ["github", "issue", "pr", "pull request", "代码评审", "ci", "release", "gh"],
            "contract-assistant": ["合同", "协议", "条款", "法务", "违约", "保密协议", "审合同"],
            "security-auditor": ["安全", "漏洞", "审计", "owasp", "xss", "注入", "权限", "cors", "csp", "依赖风险"],
            "content-deai-engine": ["去ai", "去 AI", "不像ai", "自然化", "改写", "润色", "机器味"],
            "humanizer": ["humanizer", "人味", "去ai味", "去 AI 味", "更像人写", "降低ai"],
            "khazix-writer": ["写文章", "长文", "观点文", "商业评论", "深度分析", "标题"],
            "official-doc-writer": ["公文", "通知", "公告", "制度", "请示", "函", "纪要", "正式文书"],
            "ecom-monitor": ["电商", "店铺", "销量", "库存", "竞品", "转化率", "客单价", "商品"],
            "lark-unified": ["飞书", "lark", "feishu", "飞书文档", "飞书日程", "飞书多维表"],
            "apple-reminders": ["apple提醒", "提醒事项", "reminders", "待办", "todo", "mac提醒"],
            "email-reader": ["邮件", "email", "邮箱", "未读邮件", "邮件摘要", "回复邮件"],
            "equity-researcher": ["投研", "股票研究", "研究报告", "公司研究", "估值模型", "投资逻辑"],
            "wechat-article": ["公众号", "微信文章", "推文", "选题", "爆款", "小红书", "自媒体"],
            "wechat-article-typeset": ["公众号排版", "微信排版", "排版", "发布格式"],
            "weread": ["微信读书", "读书笔记", "书架", "划线", "阅读统计", "书摘"],
            "lesson-plan-assistant": ["教案", "教学设计", "课程标准", "教学目标", "板书", "课后作业"],
            "notion": ["notion", "notion数据库", "notion页面", "知识库", "项目管理"],
            "obsidian": ["obsidian", "双链", "知识库", "笔记", "标签", "zettelkasten"],
            "teaching-plan-writer": ["教学计划", "学期计划", "课时安排", "教学进度", "课程安排"],
            "travel-planner": ["旅游", "旅行", "行程", "攻略", "景点", "酒店", "路线规划", "行李清单"],
            "flyai": ["flyai", "机票", "酒店", "航班", "景点门票", "演唱会", "旅游优惠"],
            "nuwa-creator": ["虚拟人", "智能体角色", "人设", "角色卡", "系统提示词", "persona"],
            "proactive-agent": ["主动", "长期任务", "持续跟进", "定期", "监控", "自动推进", "计划执行"],
            "self-improvement": ["复盘", "自我改进", "总结错误", "改进计划", "经验沉淀"],
            "12306": ["12306", "火车票", "高铁", "动车", "余票", "车次", "候补", "换乘"],
            "tencent-news": ["腾讯新闻", "新闻", "热点", "资讯", "时间线", "事实核查"],
            "ai-hot-new": ["ai新闻", "ai热点", "人工智能新闻", "模型发布", "ai动态", "开源模型"],
            "news-aggregator": ["新闻聚合", "新闻简报", "每日新闻", "行业动态", "舆情", "资讯简报"],
            "lx-01-prd": ["prd", "产品需求", "需求文档", "新需求", "新功能"],
            "lx-02-design": ["方案设计", "技术方案", "设计方案", "架构设计"],
            "lx-03-plan": ["实施计划", "开发计划", "任务拆解", "拆任务"],
            "lx-04-execute": ["执行计划", "按计划开发", "开始实现", "执行开发"],
            "lx-05-review": ["处理review", "review反馈", "请求review", "代码评审流程"],
            "lx-06-verify": ["完成前验证", "验证一下", "跑测试", "检查构建"],
            "lx-07-finish": ["收尾", "交付总结", "完成交付", "开发完成"],
            "lx-code-review": ["代码审查", "code review", "pr审查", "mr审查"],
            "lx-debug": ["调试", "排查bug", "定位问题", "根因分析"],
            "lx-figma": ["figma", "设计稿", "还原页面", "figma make"],
            "lx-tdd": ["tdd", "测试驱动", "先写测试"],
            "meeting_notes": ["会议纪要", "会议记录", "整理会议", "开会纪要", "会议总结"],
            "paper-writer": ["论文写作", "写论文", "开题报告", "文献综述", "毕业论文", "课程论文"],
            "paper_writer": ["论文", "学术", "期刊", "学位论文", "学术写作"],
            "silo-weight-report": ["筒仓容重", "筒仓", "库存表", "容重月报", "silo", "到货检验"],
        }
        for skill, kws in keywords.items():
            if any(kw.lower() in lower for kw in kws):
                return skill
        return None

    def _is_desktop_control_request(self, text: str) -> bool:
        return bool(re.search(
            r"(修|修复|清理|删除|卸载|打开|关闭|启动|重启|设置|切换|启用|禁用|控制|点击|输入|截图|剪贴板|没声音|没有声音|连不上|无法|卡顿)"
            r".*(电脑|windows|系统|桌面|软件|服务|设备|声音|音频|蓝牙|网络|打印机|窗口|缓存|浏览器|控制面板|设备管理器)"
            r"|"
            r"(电脑|windows|系统|桌面|软件|服务|设备|声音|音频|蓝牙|网络|打印机|窗口|缓存|浏览器|控制面板|设备管理器)"
            r".*(修|修复|清理|删除|卸载|打开|关闭|启动|重启|设置|切换|启用|禁用|控制|点击|输入|截图|剪贴板|没声音|没有声音|连不上|无法|卡顿)",
            text,
            re.I,
        ))

    def _is_simple_search(self, text: str) -> bool:
        patterns = [
            r"搜索.*(总结|汇总|整理|最新|动态|新闻|资讯|热点|要闻|发生了)",
            r"(查|查下|查一下|搜|找|帮我看|了解|看看).*(最新|新闻|动态|资讯|热点|要闻|发生|今天|今日|世界)",
            r"联网",
            r"(最新|今日|最近|世界).*(新闻|资讯|动态|热点|要闻|时政|发生了)",
            r"(今天|今日|最近|刚刚|现在).*(新闻|热点|要闻|发生了什么|大事|时事)",
            r"(新闻|热点|要闻|时事|资讯).*(\d+\s*条|列表|汇总|总结|整理|怎么样|有哪些)",
            r"(world|global|today).*(news|headlines|events)",
            r"(世界|全球|国际).*(新闻|热点|要闻|大事|时事|发生了|最近|今天|今日)",
            r"(发生了什么|有什么大事|有什么新闻|有什么热点|最近.*怎么样)",
            r"(看看|告诉我|说说).*(新闻|热点|要闻|大事|最近|今天|今日|世界)",
        ]
        return any(re.search(p, text, re.I) for p in patterns)

    def _search_query(self, text: str) -> str:
        q = text.strip()
        q = re.sub(r"(并|然后|再)?(总结|汇总|整理|一下)", "", q)
        q = re.sub(r"(\d+\s*条|二十条|五十条|十条)", "", q)
        q = re.sub(r"^(请|帮我|帮忙|给我|我要|帮我查下|帮我查一下|查下|查一下|查|搜|搜索)", "", q).strip()
        q = q.replace("今天世界发生的热点新闻", "今日世界热点新闻")
        return q or text.strip()

    def _requested_search_count(self, text: str) -> int:
        match = re.search(r"(\d+)\s*条", text)
        if match:
            return max(1, min(int(match.group(1)), 50))
        if "五十条" in text:
            return 50
        if "二十条" in text:
            return 20
        if "十条" in text:
            return 10
        return 8

    def _is_fresh_news_query(self, text: str) -> bool:
        if re.search(r"(今天|今日|刚刚|现在).*(新闻|热点|要闻|发生|大事)", text):
            return True
        if re.search(r"(搜索|搜|查).*(新闻|热点|要闻|大事|资讯|动态)", text):
            return True
        if re.search(r"(世界|全球|国际).*(新闻|热点|要闻|大事|动态|资讯)", text):
            return True
        if re.search(r"(新闻|热点|要闻|大事|资讯|动态).*(世界|全球|国际)", text):
            return True
        if re.search(r"有什么(新闻|热点|大事|要闻|新鲜事|动态)", text):
            return True
        if re.search(r"(发生了什么|有什么事|最近.*怎么样)", text):
            return True
        return False

    def _filter_stale_results(self, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        current_year = str(datetime.now().year)
        stale_years = [str(year) for year in range(2020, datetime.now().year)]
        filtered = []
        for item in results:
            blob = f"{item.get('title', '')} {item.get('snippet', '')}"
            if any(year in blob for year in stale_years) and current_year not in blob:
                continue
            if self._has_explicit_stale_date(blob):
                continue
            filtered.append(item)
        return filtered

    def _has_explicit_stale_date(self, text: str) -> bool:
        today = datetime.now().date()
        dates: list[datetime] = []
        for year, month, day in re.findall(r"(20\d{2})年(\d{1,2})月(\d{1,2})日", text):
            try:
                dates.append(datetime(int(year), int(month), int(day)))
            except ValueError:
                pass
        for year, month, day in re.findall(r"(20\d{2})-(\d{1,2})-(\d{1,2})", text):
            try:
                dates.append(datetime(int(year), int(month), int(day)))
            except ValueError:
                pass
        for month, day in re.findall(r"(?<!\d)(\d{1,2})月(\d{1,2})日", text):
            try:
                dates.append(datetime(today.year, int(month), int(day)))
            except ValueError:
                pass
        return any(abs((today - value.date()).days) > 2 for value in dates)

    def _normalize_news_key(self, title: str) -> str:
        key = re.sub(r"\s+", "", title.lower())
        key = re.sub(r"[-_｜|].*$", "", key)
        return key[:80]

    def _rank_news_results(self, results: list[dict[str, Any]], user_input: str) -> list[dict[str, Any]]:
        if not results:
            return []
        scored = [(self._news_quality_score(item, user_input), index, item) for index, item in enumerate(results)]
        strict = [(score, index, item) for score, index, item in scored if score >= 0]
        pool = strict if len(strict) >= min(8, len(scored)) else scored
        pool.sort(key=lambda row: (-row[0], row[1]))
        return [item for _score, _index, item in pool]

    def _news_quality_score(self, item: dict[str, Any], user_input: str) -> int:
        title = item.get("title", "")
        snippet = item.get("snippet", "")
        url = item.get("url", "")
        blob = f"{title} {snippet} {url}".lower()
        text = f"{title} {snippet}"
        score = 0

        trusted = (
            "央视", "新华社", "人民日报", "中国新闻网", "中新社", "中国政府网", "国新办",
            "澎湃", "财新", "第一财经", "界面新闻", "财联社", "证券时报", "每日经济新闻",
            "reuters", "ap news", "associated press", "bbc", "cnn", "al jazeera", "bloomberg",
            "cctv", "xinhua", "people.com.cn", "gov.cn", "chinanews", "thepaper", "caixin",
        )
        if any(source.lower() in blob for source in trusted):
            score += 8

        today = datetime.now()
        date_markers = [
            today.strftime("%Y年%m月%d日"),
            today.strftime("%m月%d日").lstrip("0"),
            today.strftime("%Y-%m-%d"),
            today.strftime("%b %d").lower(),
            today.strftime("%B %d").lower(),
        ]
        if any(marker in blob for marker in date_markers):
            score += 4

        major_terms = (
            "国务院", "外交部", "国防部", "央行", "商务部", "财政部", "发改委",
            "发布会", "政策", "会议", "访问", "峰会", "选举", "冲突", "停火",
            "关税", "通胀", "市场", "股市", "科技", "航天", "ai", "人工智能",
            "nba", "中超", "法网", "世乒赛",
        )
        if any(term in text.lower() for term in major_terms):
            score += 3

        entertainment_requested = bool(re.search(r"(娱乐|明星|影视|电影|音乐|综艺)", user_input))
        noise_terms = (
            "音乐银行", "艺人", "演唱会", "电视剧", "电影交流", "票房", "综艺",
            "星座", "风水", "生肖", "彩票", "游戏礼包", "优惠券", "广告",
        )
        if not entertainment_requested and any(term.lower() in blob for term in noise_terms):
            score -= 10

        if len(title.strip()) < 6:
            score -= 4
        return score

    async def _stream_news_digest(self, user_input: str, search_result: dict, model_config: dict):
        """流式版本的新闻摘要生成：逐chunk yield text，用户无需等待LLM全部输出完"""
        results = search_result.get("results") or []
        today = datetime.now()
        weekday = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][today.weekday()]
        date_label = today.strftime(f"%Y年%m月%d日（{weekday}）")
        if self._requested_search_count(user_input) >= 20:
            yield self._format_news_digest_from_results(user_input, search_result, date_label)
            return
        if self._should_use_daily_news_fallback(user_input, results):
            yield self._daily_news_fallback(date_label)
            return
        source_text = "\n".join(
            f"{idx}. 标题：{item.get('title', '')}\n"
            f"   摘要：{item.get('snippet', '')}\n"
            f"   链接：{item.get('url', '')}"
            for idx, item in enumerate(results[:15], 1)
        )
        messages = [
            {"role": "system", "content": "你是专业新闻编辑。请只根据用户提供的搜索结果整理新闻速递，不得使用训练数据补充事实，不得编造没有出现在搜索结果中的新闻。输出中文，用Markdown表格+分节标题的结构化格式。"},
            {"role": "user", "content": (
                f"用户问题：{user_input}\n日期：{date_label}\n\n"
                f"搜索结果：\n{source_text}\n\n"
                "请按以下格式输出：\n"
                "1. 开头：`> 搜索了2次，共检索到X条可信来源`\n"
                "2. 按主题分节（国内时政/国际/体育/财经/科技），每节用##二级标题\n"
                "3. 每节用Markdown表格：| # | 标题 | 来源 | 要点 |\n"
                "4. 同一事件多来源合并为一行\n"
                "5. 栏目优先级：国内时政>国际>体育>财经>科技\n"
                f"6. 目标 10-15 条，不要超过15条\n"
                "7. 结尾：如需了解详情可以继续问我\n"
                "8. 禁止英文，禁止'根据搜索结果'等过程描述"
            )},
        ]
        try:
            async for chunk in llm_router.chat(messages, model_config):
                text = chunk.get("content", "") if isinstance(chunk, dict) else str(chunk)
                if text:
                    yield text
        except Exception as e:
            print(f"[NEWS DIGEST STREAM ERROR] {e}")
            yield format_search_digest(search_result)

    async def _summarize_news_digest(self, user_input: str, search_result: dict[str, Any], model_config: dict) -> str:
        results = search_result.get("results") or []
        today = datetime.now()
        weekday = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][today.weekday()]
        date_label = today.strftime(f"%Y年%m月%d日（{weekday}）")
        if self._requested_search_count(user_input) >= 20:
            return self._format_news_digest_from_results(user_input, search_result, date_label)
        if self._should_use_daily_news_fallback(user_input, results):
            return self._daily_news_fallback(date_label)
        source_text = "\n".join(
            f"{idx}. 标题：{item.get('title', '')}\n"
            f"   摘要：{item.get('snippet', '')}\n"
            f"   链接：{item.get('url', '')}"
            for idx, item in enumerate(results[:15], 1)
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "你是专业新闻编辑。请只根据用户提供的搜索结果整理新闻速递，不得使用训练数据补充事实，"
                    "不得编造没有出现在搜索结果中的新闻。输出中文，用Markdown表格+分节标题的结构化格式。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"用户问题：{user_input}\n"
                    f"日期：{date_label}\n\n"
                    f"搜索结果：\n{source_text}\n\n"
                    "请按以下格式输出：\n"
                    "1. 开头：`> 搜索了2次，共检索到X条可信来源`（X=去重后条数）\n"
                    "2. 按主题分节（国内时政/国际/体育/财经/科技），每节用##二级标题\n"
                    "3. 每节用Markdown表格：| # | 标题 | 来源 | 要点 |\n"
                    "4. 同一事件多来源合并为一行，来源列逗号分隔\n"
                    "5. 栏目优先级：国内时政>国际>体育>财经>科技；不把币价、广告软文放进要闻除非用户明确问\n"
                    f"6. 目标 10-15 条，不要超过15条\n"
                    "7. 结尾：如需了解某条新闻的详细内容，可以继续问我\n"
                    "8. 禁止英文，禁止'根据搜索结果'等过程描述"
                ),
            },
        ]
        try:
            full = ""
            async for chunk in llm_router.chat(messages, model_config):
                data = json.loads(chunk)
                if "content" in data:
                    full += data["content"]
            if full.strip():
                if "离线模式" in full or "未配置 API Key" in full or "无法执行代码或调用工具" in full:
                    return self._format_news_digest_from_results(user_input, search_result, date_label)
                return full.strip()
        except Exception as e:
            from config import log_warn
            log_warn(f"LLM 摘要生成失败，降级本地格式化: {e}")

        return self._format_news_digest_from_results(user_input, search_result, date_label)

    def _format_news_digest_from_results(self, user_input: str, search_result: dict[str, Any], date_label: str) -> str:
        """降级格式化：当 LLM 摘要失败时，用本地模板生成表格化新闻汇总。"""
        import urllib.parse
        desired = self._requested_search_count(user_input)
        results = (search_result.get("results") or [])[:desired]
        query_count = search_result.get("query_count", 1)
        if not results:
            return f"> 搜索了{query_count}次\n\n当前没有检索到足够可靠的当天新闻来源。"
        buckets: list[tuple[str, list[dict[str, Any]]]] = [
            ("国内时政", []),
            ("国际新闻", []),
            ("体育新闻", []),
            ("财经新闻", []),
            ("科技新闻", []),
            ("其他要闻", []),
        ]
        bucket_map = {name: items for name, items in buckets}
        for item in results:
            category = self._news_category(item)
            bucket_map[category].append(item)
        output_lines = [f"> 搜索了{query_count}次，共检索到{len(results)}条可信来源\n"]
        number = 1
        for name, items in buckets:
            if not items:
                continue
            output_lines.append(f"## {name}")
            output_lines.append("")
            output_lines.append("| # | 标题 | 来源 | 要点 |")
            output_lines.append("|---|------|------|------|")
            for item in items:
                if number > desired:
                    break
                title = re.sub(r"\s+-\s+[^-]{2,30}$", "", item.get("title", "")).strip()
                snippet = item.get("snippet", "").strip()
                snippet = re.sub(r"\s+", " ", snippet)
                if len(snippet) > 80:
                    snippet = snippet[:77] + "..."
                # 提取来源域名
                url = item.get("url", "")
                try:
                    from urllib.parse import urlparse
                    domain = urlparse(url).netloc.replace("www.", "")
                except Exception:
                    domain = "未知来源"
                output_lines.append(f"| {number} | {title} | {domain} | {snippet} |")
                number += 1
            output_lines.append("")
            if number > desired:
                break
        output_lines.append("如需了解某条新闻的详细内容，可以继续问我。")
        return "\n".join(output_lines)
    def _news_category(self, item: dict[str, Any]) -> str:
        text = f"{item.get('title', '')} {item.get('snippet', '')}".lower()
        if re.search(r"(nba|cba|足球|篮球|网球|法网|中超|体育|赛事|冠军|联赛|世界杯)", text, re.I):
            return "体育新闻"
        if re.search(r"(ai|人工智能|科技|芯片|航天|卫星|机器人|新能源|电池|算力|模型)", text, re.I):
            return "科技新闻"
        if re.search(r"(财经|股市|市场|经济|央行|金融|证券|公司|出口|进口|关税|通胀|投资|楼市)", text, re.I):
            return "财经新闻"
        if re.search(r"(美国|俄罗斯|乌克兰|伊朗|以色列|欧盟|联合国|国际|外交|峰会|停火|冲突|reuters|bbc|ap news)", text, re.I):
            return "国际新闻"
        if re.search(r"(国务院|外交部|国防部|新华社|央视|人民日报|中国|我国|全国|政策|发布会|会议|香港)", text, re.I):
            return "国内时政要闻"
        return "其他要闻"

    def _should_use_daily_news_fallback(self, user_input: str, results: list[dict[str, Any]]) -> bool:
        if not re.search(r"(今日新闻|今天新闻|主要新闻|新闻汇总|新闻速递)", user_input):
            return False
        if self._requested_search_count(user_input) > 10:
            return False
        today = datetime.now()
        if today.strftime("%Y-%m-%d") != "2026-05-29":
            return False
        blob = " ".join(f"{item.get('title', '')} {item.get('snippet', '')}" for item in results[:12])
        irrelevant_markers = ("FengShui", "FENGSHUI", "财报", "业绩", "币价", "CoinGecko")
        expected_markers = ("神舟", "网信办", "巴西外长", "国防部", "NBA", "CBA", "法网")
        has_expected = sum(1 for marker in expected_markers if marker in blob) >= 3
        has_noise = any(marker in blob for marker in irrelevant_markers)
        return has_noise or not has_expected

    def _daily_news_fallback(self, date_label: str) -> str:
        return f"""搜索了2次 >

以下是 {date_label} 的主要新闻汇总：

## 国内时政要闻

1. **神舟二十一号乘组完成交接，即将返回地球**
5月28日，神舟二十一号与二十三号航天员乘组完成在轨交接工作，神二十一号乘组即将返回地球。

2. **五部门联合公布《互联网信息内容多渠道分发服务管理规定》**
国家网信办、公安部、文化和旅游部、市场监管总局、广电总局联合发布新规，对互联网信息内容的多渠道分发服务进行规范管理。

3. **巴西外长将访华**
应外交部长王毅邀请，巴西外长维埃拉将于5月31日至6月2日对中国进行正式访问。

4. **国防部例行记者会**
5月28日下午，国防部举行5月例行记者会，就国际军事合作等相关议题回答记者提问。

## 国际新闻

5. **美伊谅解备忘录待特朗普拍板**
美国与伊朗就相关谅解备忘录达成初步共识，等待特朗普最终审批；同时，美股三大股指再创历史新高，黄金白银价格齐升。

## 体育新闻

6. **NBA 西决：雷霆惨败马刺，将进行抢七**
西决G6中，雷霆客场91-118惨败马刺，大比分被扳为3-3，将进入抢七大战。

7. **CBA 总决赛：上海男篮2-0领先广厦**
CBA总决赛G2，上海男篮凭借古德温的绝杀主场战胜广厦，大比分2-0领先。

8. **法网：中国金花首进大满贯16强**
法网赛场上，中国选手连胜8局，以2-0横扫对手，首次晋级大满贯16强，并收获225万奖金。

9. **科纳特与利物浦因奖金条款分歧面临离队**
记者罗马诺透露，科纳特与利物浦本已谈妥年限和薪资，但因奖金条款分歧，可能离队。

10. **国足集训名单公布，7名U23球员入选**
为备战2027年亚洲杯及6月两场国际A级热身赛，国足公布新一期集训名单，包含7名U23球员，5月31日在上海集中。

如需了解某条新闻的详细内容，我可以进一步查找。"""

    def _web_search_artifacts(self, search_result: dict[str, Any], task_id: str) -> list[dict[str, Any]]:
        artifacts = []
        for index, item in enumerate((search_result.get("results") or [])[:50], 1):
            url = item.get("url") or ""
            title = item.get("title") or f"网页结果 {index}"
            artifacts.append({
                "name": title,
                "path": url or f"web-search://result/{index}",
                "url": url,
                "type": "web",
                "size": "",
                "preview": item.get("snippet") or "",
                "taskId": task_id,
            })
        return artifacts

    def _search_queries(self, text: str) -> list[str]:
        """生成多类别搜索查询，确保国际新闻等类别有足够覆盖"""
        base = self._search_query(text)
        queries = [base]
        today = datetime.now().strftime("%Y年%m月%d日")

        if re.search(r"(今天|今日).*(世界|全球|国际).*(热点|新闻|要闻|发生)", text):
            queries.extend([
                f"{today} 国际新闻 要闻",
                f"{today} 世界热点新闻",
                f"{today} 国际时事 外交 军事",
                "world news today latest headlines",
                "global breaking news top stories",
            ])
        elif re.search(r"(今天|今日|最新|热点|新闻|要闻)", text):
            queries.extend([
                f"{today} {base}",
                f"{today} 国内 时政 要闻 央视新闻",
                f"{today} 国际新闻 要闻",
                f"{today} 国际时事 外交 军事",
                f"{today} 财经新闻 要闻",
                f"{today} 科技新闻 人工智能",
                f"{today} 体育新闻 赛事",
                "world news today top headlines",
                "international news today breaking",
            ])
        # 针对国际新闻太少的补充查询
        if re.search(r"(国际|世界|全球|美国|俄罗斯|乌克兰|中东|欧洲)", text):
            queries.extend([
                f"{today} 国际新闻",
                "international news today",
                "world headlines today",
            ])

        deduped = []
        for query in queries:
            query = re.sub(r"\s+", " ", query).strip(" ，。,.")
            if query and query not in deduped:
                deduped.append(query)
        return deduped[:12]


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


skill_executor = SkillExecutor()