"""工具执行调度 Mixin：工具调用解析、执行、安全检查、重试"""

import json
from services.skill_executor._shared import (
    _RE_TOOL_MARKER, _RE_TOOL_MARKER_ALT, _RE_JSON_FROM_LLM, _RE_NO_MODULE,
    _split_llm_for_chat, _is_tool_failure, _failure_signature,
    _failure_strategy_hint, _cfg,
    ast, asyncio, json, os, shutil, time, uuid, re,
    task_manager,
    _python_exec, _search_web, _read_file, _write_file, _list_files,
    _get_memory, _write_memory, _generate_image, _speech_to_text, _text_to_speech,
)


from typing import Any, Optional

class ToolRunnerMixin:
    """工具解析、执行调度、安全拦截、自动修复、反思策略"""

    async def _execute_native_tools(self, tool_calls: dict, work_dir: str, task_id: str, skill_name: str | None = None) -> tuple[Optional[str], list[dict[str, Any]], list[dict[str, Any]]]:
        """Execute native function calls from the LLM API (not XML text)."""
        all_results = []
        all_events: list[dict[str, Any]] = []
        all_arts: list[dict[str, Any]] = []

        for idx in sorted(tool_calls.keys()):
            tc = tool_calls[idx]
            name = tc.get("name", "")
            args_str = tc.get("arguments", "{}")
            try:
                args = json.loads(args_str) if isinstance(args_str, str) else args_str
            except (json.JSONDecodeError, TypeError):
                args = {}

            # Map common tool names
            tool_map = {
                "exec": "exec", "bash": "exec", "shell": "exec",
                "read": "read", "read_file": "read",
                "write": "write", "write_to_file": "write",
                "ls": "list_files", "list_files": "list_files",
                "search": "search", "web_search": "search",
                "python": "python_exec",
            }
            mapped_name = tool_map.get(name, name)

            # Build a tool call dict that _run_tool understands
            call = {"tool": mapped_name, "arguments": args}
            output, events, arts = await self._run_tool(mapped_name, args, work_dir, task_id)
            if output:
                all_results.append(f"[{name}]: {output[:3000]}")
            all_events.extend(events)
            all_arts.extend(arts)

        result = "\n\n".join(all_results) if all_results else None
        return result, all_events, all_arts

    async def _execute_tool(self, text: str, work_dir: str, task_id: str, skill_name: str | None = None) -> tuple[Optional[str], list[dict[str, Any]], list[dict[str, Any]]]:
        """从 LLM 回复中提取并执行工具调用，返回 (结果文本, SSE事件列表, 产物列表)"""
        # 优先解析 function_calls XML (DeepSeek V4 Pro) 和 tool_calls (Claude/Anthropic)
        fc_calls = self._parse_function_calls_xml(text)
        if not fc_calls:
            fc_calls = self._parse_tool_calls_xml(text)
        if fc_calls:
            all_results = []
            all_events: list[dict[str, Any]] = []
            all_arts: list[dict[str, Any]] = []
            for call in fc_calls[:6]:
                output, call_events, arts = await self._run_tool(call.get("tool", ""), call.get("arguments", {}), work_dir, task_id)
                all_results.append(output)
                all_events.extend(call_events)
                all_arts.extend(arts)
            return "\n\n".join(all_results), all_events, all_arts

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


    def _parse_function_calls_xml(self, text: str) -> list[dict]:
        """Parse <function_calls><invoke name="tool">...</invoke></function_calls> format (DeepSeek V4 Pro)."""
        calls = []
        pattern = re.compile(
            r'<function_calls>\s*<invoke\s+name=["\']([^"\']+)["\']>([\s\S]*?)</invoke>\s*</function_calls>',
            re.DOTALL,
        )
        for match in pattern.finditer(text):
            tool = match.group(1).strip()
            params_raw = match.group(2).strip()
            args = {}
            # 解析 <parameter name="xxx">value</parameter>
            for param in re.finditer(
                r'<parameter\s+name=["\']([^"\']+)["\']>([\s\S]*?)</parameter>',
                params_raw,
                re.DOTALL,
            ):
                args[param.group(1).strip()] = param.group(2).strip()
            if not args:
                # 也尝试 JSON 参数格式
                try:
                    args = json.loads(params_raw)
                except (json.JSONDecodeError, TypeError):
                    pass
            if tool:
                calls.append({"tool": tool, "arguments": args})
        return calls

    def _parse_tool_calls_xml(self, text: str) -> list[dict]:
        """Parse <tool_calls><invoke name="tool">...</invoke></tool_calls> format."""
        calls = []
        pattern = re.compile(
            r'<tool_calls>\s*<invoke\s+name=["\']([^"\']+)["\']>([\s\S]*?)</invoke>\s*</tool_calls>',
            re.DOTALL,
        )
        for match in pattern.finditer(text):
            tool = match.group(1).strip()
            params_raw = match.group(2).strip()
            args = {}
            for param in re.finditer(
                r'<parameter\s+name=["\']([^"\']+)["\']\s+string=["\']([^"\']*)["\']>([\s\S]*?)</parameter>',
                params_raw,
                re.DOTALL,
            ):
                val = param.group(3).strip()
                try:
                    if val.lower() == 'true': val = 'true'
                    elif val.lower() == 'false': val = 'false'
                except: pass
                args[param.group(1).strip()] = val
            if not args:
                try:
                    args = json.loads(params_raw)
                except (json.JSONDecodeError, TypeError):
                    pass
            if tool:
                calls.append({"tool": tool, "arguments": args})
        return calls

    def _parse_dsml_tool_calls(self, text: str) -> list[dict]:
        calls: list[dict] = []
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
        m = _RE_JSON_FROM_LLM.search(text)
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
            m = _RE_NO_MODULE.search(error_output)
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



    def _extract_python_blocks(self, text: str) -> list[str]:
        return re.findall(r"```python\n(.*?)```", text, re.DOTALL)
