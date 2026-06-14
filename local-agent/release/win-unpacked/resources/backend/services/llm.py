import json
import asyncio
import uuid
import httpx
from typing import AsyncGenerator, Optional

class LLMRouter:
    """统一模型路由，自动适配不同 API 格式"""

    async def chat(
        self,
        messages: list[dict],
        model_config: dict,
        stream: bool = True,
        tools: list[dict] = None,
        tool_choice: str = "auto",
    ) -> AsyncGenerator[str, None]:
        """统一聊天入口（流式），自动适配不同 API 格式。

        当 tools 不为 None 时，流式 chunk 中会包含 function calling 的 tool_calls delta。
        每个 chunk 格式: {"content": str, "tool_calls_delta": list}
        """
        provider = model_config.get("provider", "ollama")
        api_key = model_config.get("api_key", "")
        has_key = bool(api_key) or provider == "ollama"

        if not has_key:
            mock_response = (
                "Agent X 当前处于**离线模式**（未配置 API Key）。\n\n"
                "**如何启用完整功能：**\n\n"
                "1. **Ollama（推荐，免费）**：安装 Ollama 后运行 `ollama serve`，在设置中刷新本地模型\n"
                "2. **云端 API**：在设置 → 模型管理中添加 API Key（支持 OpenAI / DeepSeek / 通义 / GLM 等 OpenAI 兼容接口）\n"
                "3. **Anthropic**：添加 Anthropic API Key 使用 Claude 模型\n\n"
                "离线模式下仅可使用关键词匹配回复，无法执行代码或调用工具。"
            )
            for i in range(0, len(mock_response), 20):
                yield json.dumps({"content": mock_response[i:i+20]})
                await asyncio.sleep(0.02)
            return

        if provider == "ollama":
            async for chunk in self._chat_ollama(messages, model_config, stream, tools=tools, tool_choice=tool_choice):
                yield chunk
        elif provider == "anthropic":
            async for chunk in self._chat_anthropic(messages, model_config, stream, tools=tools, tool_choice=tool_choice):
                yield chunk
        else:
            async for chunk in self._chat_openai_compatible(messages, model_config, stream, tools=tools, tool_choice=tool_choice):
                yield chunk

    async def chat_complete(
        self,
        messages: list[dict],
        model_config: dict,
        tools: Optional[list[dict]] = None,
        tool_choice: str = "auto",
    ) -> dict:
        """非流式聊天 + function calling 支持

        Returns:
            {"content": str, "tool_calls": list[dict], "error": str | None}
        """
        provider = model_config.get("provider", "ollama")
        api_key = model_config.get("api_key", "")
        has_key = bool(api_key) or provider == "ollama"

        if not has_key:
            return {"content": "", "tool_calls": [], "error": "未配置 API Key 或本地模型"}

        if provider == "ollama":
            return await self._chat_ollama_complete(messages, model_config, tools, tool_choice)
        elif provider == "anthropic":
            return await self._chat_anthropic_complete(messages, model_config, tools, tool_choice)
        else:
            return await self._chat_openai_compatible_complete(messages, model_config, tools, tool_choice)

    async def _chat_openai_compatible_complete(
        self, messages, config, tools=None, tool_choice="auto"
    ) -> dict:
        base_url = config.get("base_url", "https://api.openai.com/v1").rstrip("/")
        api_key = config.get("api_key", "")
        if not api_key:
            return {"content": "", "tool_calls": [], "error": "未配置 API Key"}

        request_body = {
            "model": config["model_id"],
            "messages": messages,
            "stream": False,
            "temperature": 0.7,
        }

        if tools:
            formatted_tools = []
            for tool in tools:
                formatted_tools.append({
                    "type": "function",
                    "function": {
                        "name": tool.get("name", ""),
                        "description": tool.get("description", ""),
                        "parameters": tool.get("parameters", {"type": "object", "properties": {}}),
                    }
                })
            request_body["tools"] = formatted_tools
            request_body["tool_choice"] = tool_choice

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=request_body,
                )
                if response.status_code != 200:
                    body = response.text[:200]
                    return {"content": "", "tool_calls": [], "error": f"API 错误 {response.status_code}: {body}"}

                data = response.json()
                choice = data.get("choices", [{}])[0]
                message = choice.get("message", {})
                content = message.get("content", "") or ""
                raw_tool_calls = message.get("tool_calls", []) or []

                tool_calls = []
                for tc in raw_tool_calls:
                    tool_calls.append({
                        "id": tc.get("id", ""),
                        "function": {
                            "name": tc.get("function", {}).get("name", ""),
                            "arguments": tc.get("function", {}).get("arguments", "{}"),
                        }
                    })
                return {"content": content, "tool_calls": tool_calls, "error": None}
        except httpx.ConnectError:
            return {"content": "", "tool_calls": [], "error": "无法连接 API 服务"}
        except Exception as e:
            return {"content": "", "tool_calls": [], "error": str(e)}

    async def _chat_ollama_complete(
        self, messages, config, tools=None, tool_choice="auto"
    ) -> dict:
        base_url = config.get("base_url", "http://localhost:11434").rstrip("/")
        request_body = {"model": config["model_id"], "messages": messages, "stream": False}
        if tools:
            request_body["tools"] = tools

        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(f"{base_url}/api/chat", json=request_body)
                if response.status_code != 200:
                    return {"content": "", "tool_calls": [], "error": f"Ollama 不可用 (HTTP {response.status_code})"}
                data = response.json()
                message = data.get("message", {})
                content = message.get("content", "") or ""
                raw_tool_calls = message.get("tool_calls", []) or []
                tool_calls = []
                for tc in raw_tool_calls:
                    tool_calls.append({
                        "id": tc.get("id", str(uuid.uuid4())[:8]),
                        "function": {
                            "name": tc.get("function", {}).get("name", ""),
                            "arguments": json.dumps(tc.get("function", {}).get("arguments", {}), ensure_ascii=False),
                        }
                    })
                return {"content": content, "tool_calls": tool_calls, "error": None}
        except httpx.ConnectError:
            return {"content": "", "tool_calls": [], "error": "无法连接 Ollama (localhost:11434)"}
        except Exception as e:
            return {"content": "", "tool_calls": [], "error": str(e)}

    async def _chat_anthropic_complete(
        self, messages, config, tools=None, tool_choice="auto"
    ) -> dict:
        base_url = config.get("base_url", "https://api.anthropic.com/v1").rstrip("/")
        api_key = config.get("api_key", "")
        if not api_key:
            return {"content": "", "tool_calls": [], "error": "未配置 Anthropic API Key"}

        system = ""
        api_messages = []
        for m in messages:
            if m["role"] == "system":
                system = m["content"]
            else:
                api_messages.append(m)

        request_body = {
            "model": config["model_id"], "max_tokens": 4096,
            "messages": api_messages, "stream": False,
        }
        if system:
            request_body["system"] = system

        if tools:
            anthropic_tools = []
            for tool in tools:
                anthropic_tools.append({
                    "name": tool.get("name", ""),
                    "description": tool.get("description", ""),
                    "input_schema": tool.get("parameters", {"type": "object", "properties": {}}),
                })
            request_body["tools"] = anthropic_tools

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{base_url}/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json=request_body,
                )
                if response.status_code != 200:
                    body = response.text[:200]
                    return {"content": "", "tool_calls": [], "error": f"Anthropic API 错误 {response.status_code}: {body}"}

                data = response.json()
                content = ""
                tool_calls = []
                for block in data.get("content", []):
                    if block.get("type") == "text":
                        content += block.get("text", "")
                    elif block.get("type") == "tool_use":
                        tool_calls.append({
                            "id": block.get("id", ""),
                            "function": {
                                "name": block.get("name", ""),
                                "arguments": json.dumps(block.get("input", {}), ensure_ascii=False),
                            }
                        })
                return {"content": content, "tool_calls": tool_calls, "error": None}
        except httpx.ConnectError:
            return {"content": "", "tool_calls": [], "error": "无法连接 Anthropic API"}
        except Exception as e:
            return {"content": "", "tool_calls": [], "error": str(e)}

    # ========== 流式方法 ==========

    async def _chat_openai_compatible(
        self, messages: list[dict], config: dict, stream: bool,
        tools: list[dict] = None, tool_choice: str = "auto",
    ) -> AsyncGenerator[str, None]:
        base_url = config.get("base_url", "https://api.openai.com/v1").rstrip("/")
        api_key = config.get("api_key", "")
        if not api_key:
            yield json.dumps({"error": "未配置 API Key"})
            return
        request_body = {"model": config["model_id"], "messages": messages, "stream": stream, "temperature": 0.7}
        if tools:
            formatted_tools = []
            for tool in tools:
                formatted_tools.append({
                    "type": "function",
                    "function": {
                        "name": tool.get("name", ""),
                        "description": tool.get("description", ""),
                        "parameters": tool.get("parameters", {"type": "object", "properties": {}}),
                    }
                })
            request_body["tools"] = formatted_tools
            request_body["tool_choice"] = tool_choice
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=request_body,
            ) as response:
                if response.status_code != 200:
                    body = await response.aread()
                    yield json.dumps({"error": f"API 错误 {response.status_code}: {body.decode()[:200]}"})
                    return
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            parsed = json.loads(data)
                            delta = parsed.get("choices", [{}])[0].get("delta", {})
                            content_text = delta.get("content", "")
                            # Extract tool_calls delta (OpenAI streaming format)
                            tc_delta = delta.get("tool_calls")
                            tc_out = None
                            if tc_delta:
                                tc_out = []
                                for tc in tc_delta:
                                    func = tc.get("function", {})
                                    tc_out.append({
                                        "index": tc.get("index", 0),
                                        "id": tc.get("id", ""),
                                        "function": {
                                            "name": func.get("name", ""),
                                            "arguments": func.get("arguments", ""),
                                        },
                                    })
                            chunk = {"content": content_text}
                            if tc_out:
                                chunk["tool_calls_delta"] = tc_out
                            if content_text or tc_out:
                                yield json.dumps(chunk, ensure_ascii=False)
                        except json.JSONDecodeError:
                            pass

    async def _chat_ollama(
        self, messages: list[dict], config: dict, stream: bool,
        tools: list[dict] = None, tool_choice: str = "auto",
    ) -> AsyncGenerator[str, None]:
        base_url = config.get("base_url", "http://localhost:11434").rstrip("/")
        request_body = {"model": config["model_id"], "messages": messages, "stream": stream}
        if tools:
            request_body["tools"] = tools
            request_body["tool_choice"] = tool_choice
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                async with client.stream(
                    "POST",
                    f"{base_url}/api/chat",
                    json=request_body,
                ) as response:
                    if response.status_code != 200:
                        yield json.dumps({"error": f"Ollama 不可用 (HTTP {response.status_code})"})
                        return
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            parsed = json.loads(line)
                            msg = parsed.get("message", {})
                            content_text = msg.get("content", "")
                            # Ollama streaming tool_calls
                            tc_raw = msg.get("tool_calls")
                            tc_out = None
                            if tc_raw:
                                tc_out = []
                                for tc in tc_raw:
                                    tc_out.append({
                                        "index": tc.get("index", 0),
                                        "id": tc.get("id", str(uuid.uuid4())[:8]),
                                        "function": {
                                            "name": tc.get("function", {}).get("name", ""),
                                            "arguments": json.dumps(tc.get("function", {}).get("arguments", {}), ensure_ascii=False),
                                        },
                                    })
                            chunk = {"content": content_text}
                            if tc_out:
                                chunk["tool_calls_delta"] = tc_out
                            if content_text or tc_out:
                                yield json.dumps(chunk, ensure_ascii=False)
                            if parsed.get("done"):
                                break
                        except json.JSONDecodeError:
                            pass
        except httpx.ConnectError:
            yield json.dumps({"error": "无法连接 Ollama"})

    async def _chat_anthropic(
        self, messages: list[dict], config: dict, stream: bool,
        tools: list[dict] = None, tool_choice: str = "auto",
    ) -> AsyncGenerator[str, None]:
        base_url = config.get("base_url", "https://api.anthropic.com/v1").rstrip("/")
        api_key = config.get("api_key", "")
        if not api_key:
            yield json.dumps({"error": "未配置 Anthropic API Key"})
            return
        system = ""
        api_messages = []
        for m in messages:
            if m["role"] == "system":
                system = m["content"]
            else:
                api_messages.append(m)
        request_body = {"model": config["model_id"], "max_tokens": 4096, "system": system, "messages": api_messages, "stream": stream}
        if tools:
            anthropic_tools = []
            for tool in tools:
                anthropic_tools.append({
                    "name": tool.get("name", ""),
                    "description": tool.get("description", ""),
                    "input_schema": tool.get("parameters", {"type": "object", "properties": {}}),
                })
            request_body["tools"] = anthropic_tools
            request_body["tool_choice"] = tool_choice
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST", f"{base_url}/messages",
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json=request_body,
            ) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        try:
                            parsed = json.loads(line[6:])
                            evt_type = parsed.get("type", "")
                            if evt_type == "content_block_delta":
                                delta = parsed.get("delta", {})
                                text = delta.get("text", "")
                                input_json = delta.get("partial_json", "")
                                chunk = {"content": text}
                                if input_json:
                                    chunk["tool_calls_delta"] = [{"index": parsed.get("index", 0), "function": {"arguments": input_json}}]
                                if text or input_json:
                                    yield json.dumps(chunk, ensure_ascii=False)
                        except json.JSONDecodeError:
                            pass

    async def list_ollama_models(self, base_url: str = "http://localhost:11434") -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{base_url.rstrip('/')}/api/tags")
                if resp.status_code == 200:
                    data = resp.json()
                    return [m["name"] for m in data.get("models", [])]
        except Exception:
            pass
        return []

llm_router = LLMRouter()
