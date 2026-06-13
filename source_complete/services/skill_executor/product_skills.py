"""产品技能路由 Mixin：stock/browser/web_builder/skill_creator/research/wps/file/office"""

from services.skill_executor._shared import (
    _cfg, json, os, re, time, uuid,
    _search_web, _python_exec, _is_tool_failure, task_manager,
)


from typing import Any

class ProductSkillsMixin:
    """各产品技能的路由执行入口"""

    def _has_wps_credential(self) -> bool:
        return _cfg.get_wps_sid() is not None


    def _check_wps_status(self) -> dict[str, Any]:
        sid = _cfg.get_wps_sid()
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


