"""
Agent X - Skill Executor v3.2 (重构版)
拆分为 Mixin 架构:
  - SkillMatcherMixin:     技能匹配 + 意图分析
  - NewsProcessorMixin:    新闻排名 + 评分 + 摘要
  - ToolRunnerMixin:       工具解析 + 执行 + 安全
  - ProductSkillsMixin:    产品技能路由
  - OfficeGeneratorMixin:  Office 文档生成
  - PromptBuilderMixin:    系统提示词 + 格式化
  - WebBuilderMixin:       Web Builder 模板
"""

import asyncio
import json
import uuid
from typing import AsyncGenerator, Any, Optional

from services.skill_executor._shared import (
    _TOOLS_DEF, _RE_CODE_BLOCK, _RE_TOOL_MARKER, _RE_TOOL_MARKER_ALT,
    _RE_CLEAN_CODE_BLOCK, _RE_CLEAN_DSML, _RE_CLEAN_TOOL_JSON_DQ,
    _RE_CLEAN_TOOL_JSON_SQ, _RE_SKILL_BRACKET, _RE_SKILL_SLASH,
    _RE_JSON_FROM_LLM, _RE_NO_MODULE,
    _split_llm_for_chat, _is_tool_failure, _failure_signature,
    _failure_strategy_hint, _collect_artifacts_fast,
    llm_router, skill_loader, execute_code, task_manager,
    _search_web, _read_file, _write_file, _list_files,
    _python_exec, _get_memory, _write_memory,
    _generate_image, _speech_to_text, _text_to_speech,
    _cfg,
    time,
)
from services.web_search import format_search_digest, classify_result, ensure_min_per_category
from services.skill_executor.skill_matcher import SkillMatcherMixin
from services.skill_executor.news_processor import NewsProcessorMixin
from services.skill_executor.tool_runner import ToolRunnerMixin
from services.skill_executor.product_skills import ProductSkillsMixin
from services.skill_executor.office_generator import OfficeGeneratorMixin
from services.skill_executor.prompt_builder import PromptBuilderMixin
from services.skill_executor.web_builder import WebBuilderMixin


class SkillExecutor(
    SkillMatcherMixin,
    NewsProcessorMixin,
    ToolRunnerMixin,
    ProductSkillsMixin,
    OfficeGeneratorMixin,
    PromptBuilderMixin,
    WebBuilderMixin,
):
    """
    Agent X 核心执行引擎 v3.2
    真实 LLM + 技能匹配 + 工具调用 + 代码执行
    - Plan模式：LLM制定计划后等待用户确认，不执行代码
    - Ask模式：纯对话，禁止代码执行
    - Craft模式：全功能执行（工具调用 + Python执行 + 多轮迭代）
    """

    def __init__(self):
        self.llm = llm_router
        self._fail_sigs: list[str] = []   # 最近失败签名
        self._fail_count = 0               # 连续失败计数
        self._mode_fail_count = 0          # 模式级失败计数
        self._max_mode_fails = 2           # 触发模式切换的阈值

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
                return await asyncio.wait_for(
                    _search_web(candidate, max_results=desired_count),
                    timeout=15,
                )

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
                # web_search imports moved to top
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
            tool_calls_accumulated = {}  # index -> {id, name, arguments}
            has_error = False
            async for chunk in llm_router.chat(messages, model_config, tools=_TOOLS_DEF):
                try:
                    data = json.loads(chunk)
                    if "content" in data:
                        text_chunk = data["content"]
                        if text_chunk:
                            full_response += text_chunk
                            yield json.dumps({"type": "text", "content": text_chunk})
                    if "tool_calls_delta" in data:
                        for tc in data["tool_calls_delta"]:
                            idx = tc.get("index", 0)
                            if idx not in tool_calls_accumulated:
                                tool_calls_accumulated[idx] = {"id": "", "name": "", "arguments": ""}
                            if tc.get("id"):
                                tool_calls_accumulated[idx]["id"] = tc["id"]
                            fn = tc.get("function", {})
                            if fn.get("name"):
                                tool_calls_accumulated[idx]["name"] = fn["name"]
                            if fn.get("arguments"):
                                tool_calls_accumulated[idx]["arguments"] += fn["arguments"]
                    if "error" in data:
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

            # Determine if we have native tool calls (from API) or XML tool calls (from text)
            has_native_tools = len(tool_calls_accumulated) > 0
            last_response = full_response
            chat_text, has_exec = _split_llm_for_chat(full_response)
            has_exec = has_exec or has_native_tools

            await task_manager.emit_step(task_id, {
                "stepId": step_llm, "type": "model_call", "status": "completed",
                "title": "推理完成",
                "detail": chat_text[:500] if chat_text else None,
                "timestamp": int(time.time() * 1000),
            })

            if chat_text and not has_exec and not ('<tool_calls>' in full_response or '<function_calls>' in full_response or '<invoke' in full_response):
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

            # Execute native tool calls if available, otherwise try XML parsing
            if has_native_tools:
                tool_result_text, tool_events, tool_artifacts = await self._execute_native_tools(
                    tool_calls_accumulated, work_dir, task_id, skill_name
                )
                tool_calls_accumulated = {}
            else:
                tool_result_text, tool_events, tool_artifacts = await self._execute_tool(full_response, work_dir, task_id, skill_name=skill_name)
            if not tool_result_text and not tool_events:
                break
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



# 全局单例
skill_executor = SkillExecutor()