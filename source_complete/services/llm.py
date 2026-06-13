"""
LLM Router — unified model routing with connection pooling.
Supports OpenAI-compatible, Anthropic, and Ollama backends.
"""
import json
import asyncio
import uuid
import os
import httpx
from typing import AsyncGenerator, Optional



def _resolve_api_key(model_config: dict) -> str:
    """Resolve API key with fallback: request > model_configs.json > env vars.

    Priority:
    1. api_key from request body (already set in model_config)
    2. api_key from model_configs.json (match by provider or model_id)
    3. Environment variables (DEEPSEEK_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, etc.)
    """
    api_key = model_config.get("api_key", "")
    if api_key:
        return api_key

    # Fallback: look up from model_configs.json
    provider = model_config.get("provider", "")
    model_id = model_config.get("model_id", "")
    try:
        from config import AGENT_DIR
        configs_path = AGENT_DIR / "model_configs.json"
        if configs_path.exists():
            configs = json.loads(configs_path.read_text(encoding="utf-8"))
            for cfg in configs:
                if not cfg.get("enabled", True):
                    continue
                if cfg.get("api_key") and (
                    cfg.get("provider") == provider
                    or cfg.get("model_id") == model_id
                ):
                    return cfg["api_key"]
    except Exception:
        pass

    # Fallback: environment variables by provider
    env_map = {
        "deepseek": "DEEPSEEK_API_KEY",
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "qwen": "QWEN_API_KEY",
        "glm": "GLM_API_KEY",
        "kimi": "KIMI_API_KEY",
        "hunyuan": "HUNYUAN_API_KEY",
    }
    env_key = env_map.get(provider)
    if env_key:
        val = os.environ.get(env_key, "")
        if val:
            return val


    return ""

def _resolve_siliconflow_config(model_config: dict) -> dict | None:
    """Build a fallback config pointing to SiliconFlow when primary API is rate-limited.
    
    Returns a new model_config dict with SiliconFlow base_url/api_key if available,
    or None if SiliconFlow is not configured.
    """
    sf_key = os.environ.get("SILICONFLOW_API_KEY", "")
    sf_url = os.environ.get("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
    if not sf_key:
        return None
    
    # Map DeepSeek model IDs to SiliconFlow equivalents
    model_id = model_config.get("model_id", "")
    sf_model_map = {
        "deepseek-v4-pro": "deepseek-ai/DeepSeek-V4-Pro",
        "deepseek-v4-flash": "deepseek-ai/DeepSeek-V4-Flash",
        "deepseek-v3": "deepseek-ai/DeepSeek-V3",
        "deepseek-v3.2": "deepseek-ai/DeepSeek-V3.2",
        "deepseek-r1": "deepseek-ai/DeepSeek-R1",
        "deepseek-chat": "deepseek-ai/DeepSeek-V3",
        "deepseek-reasoner": "deepseek-ai/DeepSeek-R1",
    }
    sf_model = sf_model_map.get(model_id.lower())
    if not sf_model:
        # Try direct passthrough (SiliconFlow may support the same model ID)
        sf_model = model_id
    
    return {
        "provider": "deepseek",  # Still OpenAI-compatible
        "model_id": sf_model,
        "base_url": sf_url,
        "api_key": sf_key,
        "_is_fallback": True,  # Flag for logging
    }

def _format_openai_tools(tools: list[dict]) -> list[dict]:
    """Convert AgentX tool schema → OpenAI function calling format."""
    formatted = []
    for tool in tools:
        formatted.append({
            "type": "function",
            "function": {
                "name": tool.get("name", ""),
                "description": tool.get("description", ""),
                "parameters": tool.get("parameters", {"type": "object", "properties": {}}),
            },
        })
    return formatted


def _format_anthropic_tools(tools: list[dict]) -> list[dict]:
    """Convert AgentX tool schema → Anthropic tool use format."""
    formatted = []
    for tool in tools:
        formatted.append({
            "name": tool.get("name", ""),
            "description": tool.get("description", ""),
            "input_schema": tool.get("parameters", {"type": "object", "properties": {}}),
        })
    return formatted


def _extract_openai_tool_calls(message: dict) -> list[dict]:
    """Parse OpenAI tool_calls from a non-streaming response message."""
    tool_calls = []
    for tc in message.get("tool_calls", []) or []:
        tool_calls.append({
            "id": tc.get("id", ""),
            "function": {
                "name": tc.get("function", {}).get("name", ""),
                "arguments": tc.get("function", {}).get("arguments", "{}"),
            },
        })
    return tool_calls


def _extract_anthropic_content(data: dict) -> tuple[str, list[dict]]:
    """Parse Anthropic non-streaming response → (content, tool_calls)."""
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
                },
            })
    return content, tool_calls


def _extract_ollama_tool_calls(message: dict) -> list[dict]:
    """Parse Ollama tool_calls from response message."""
    tool_calls = []
    for tc in message.get("tool_calls", []) or []:
        tool_calls.append({
            "id": tc.get("id", str(uuid.uuid4())[:8]),
            "function": {
                "name": tc.get("function", {}).get("name", ""),
                "arguments": json.dumps(
                    tc.get("function", {}).get("arguments", {}), ensure_ascii=False
                ),
            },
        })
    return tool_calls


_OFFLINE_GUIDE = (
    "Agent X 当前处于**离线模式**（未配置 API Key）。\n\n"
    "**如何启用完整功能：**\n\n"
    "1. **Ollama（推荐，免费）**：安装 Ollama 后运行 `ollama serve`，在设置中刷新本地模型\n"
    "2. **云端 API**：在设置 → 模型管理中添加 API Key（支持 OpenAI / DeepSeek / 通义 / GLM 等 OpenAI 兼容接口）\n"
    "3. **Anthropic**：添加 Anthropic API Key 使用 Claude 模型\n\n"
    "离线模式下仅可使用关键词匹配回复，无法执行代码或调用工具。"
)


class LLMRouter:
    """Unified model router with shared connection pool for all backends."""

    # Concurrency & retry config
    _MAX_CONCURRENT = 2          # max simultaneous LLM API calls (conservative for rate limits)
    _MAX_RETRIES = 1             # retry attempts (fail fast → SiliconFlow fallback)
    _BASE_BACKOFF = 1.0          # initial backoff seconds (fail fast → SiliconFlow fallback)
    _RETRY_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self) -> None:
        self._client: Optional[httpx.AsyncClient] = None
        self._semaphore = asyncio.Semaphore(self._MAX_CONCURRENT)

    def _should_retry(self, status_code: int) -> bool:
        """Check if a status code warrants retry."""
        return status_code in self._RETRY_STATUS_CODES

    async def _get_client(self) -> httpx.AsyncClient:
        """Lazy-init shared client with connection pooling."""
        if self._client is None or self._client.is_closed:
            limits = httpx.Limits(
                max_connections=20,
                max_keepalive_connections=10,
                keepalive_expiry=30.0,
            )
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=10.0, read=25.0, write=10.0),
                limits=limits,
            )
        return self._client

    async def close(self) -> None:
        """Release shared connection pool (call on shutdown)."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    # ── public API ──────────────────────────────────────────────────────

    async def chat(
        self,
        messages: list[dict],
        model_config: dict,
        stream: bool = True,
        tools: list[dict] = None,
        tool_choice: str = "auto",
    ) -> AsyncGenerator[str, None]:
        """Streaming chat with automatic provider routing."""
        provider = model_config.get("provider", "ollama")
        api_key = _resolve_api_key(model_config)
        # Patch model_config so downstream methods also get the resolved key
        model_config["api_key"] = api_key
        has_key = bool(api_key) or provider == "ollama"

        if not has_key:
            # Simulate streaming with larger chunks for better throughput
            chunk_size = 80
            for i in range(0, len(_OFFLINE_GUIDE), chunk_size):
                yield json.dumps({"content": _OFFLINE_GUIDE[i : i + chunk_size]})
                await asyncio.sleep(0.01)
            return

        if provider == "ollama":
            async for chunk in self._chat_ollama(messages, model_config, stream, tools, tool_choice):
                yield chunk
        elif provider == "anthropic":
            async for chunk in self._chat_anthropic(messages, model_config, stream, tools, tool_choice):
                yield chunk
        else:
            async for chunk in self._chat_openai_compatible(messages, model_config, stream, tools, tool_choice):
                yield chunk

    async def chat_complete(
        self,
        messages: list[dict],
        model_config: dict,
        tools: Optional[list[dict]] = None,
        tool_choice: str = "auto",
    ) -> dict:
        """Non-streaming chat with function calling support."""
        provider = model_config.get("provider", "ollama")
        api_key = _resolve_api_key(model_config)
        model_config["api_key"] = api_key
        has_key = bool(api_key) or provider == "ollama"

        if not has_key:
            return {"content": "", "tool_calls": [], "error": "未配置 API Key 或本地模型"}

        if provider == "ollama":
            return await self._chat_ollama_complete(messages, model_config, tools, tool_choice)
        elif provider == "anthropic":
            return await self._chat_anthropic_complete(messages, model_config, tools, tool_choice)
        else:
            return await self._chat_openai_compatible_complete(messages, model_config, tools, tool_choice)

    # ── OpenAI-compatible (complete) ────────────────────────────────────

    async def _chat_openai_compatible_complete(
        self, messages, config, tools=None, tool_choice="auto"
    ) -> dict:
        base_url = config.get("base_url", "https://api.openai.com/v1").rstrip("/")
        api_key = config.get("api_key", "")
        if not api_key:
            return {"content": "", "tool_calls": [], "error": "未配置 API Key"}

        request_body = {
            "model": config["model_id"], "messages": messages,
            "stream": False, "temperature": 0.7,
        }
        if tools:
            request_body["tools"] = _format_openai_tools(tools)
            request_body["tool_choice"] = tool_choice

        primary_failed = False
        last_error = ""

        # ── Phase 1: Primary API with concurrency gate + retry ──
        async with self._semaphore:
            for attempt in range(self._MAX_RETRIES + 1):
                try:
                    client = await self._get_client()
                    response = await client.post(
                        f"{base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {api_key}"},
                        json=request_body,
                    )
                    if response.status_code != 200:
                        if self._should_retry(response.status_code) and attempt < self._MAX_RETRIES:
                            import random as _rng
                            jitter = _rng.uniform(0.5, 1.5)
                            backoff = self._BASE_BACKOFF * (2 ** attempt) * jitter
                            print(f"[LLM] {response.status_code} retry {attempt+1}/{self._MAX_RETRIES}, wait {backoff:.1f}s")
                            await asyncio.sleep(backoff)
                            continue
                        last_error = f"API 错误 {response.status_code}: {response.text[:200]}"
                        primary_failed = True
                        break
                    data = response.json()
                    message = data.get("choices", [{}])[0].get("message", {})
                    return {
                        "content": message.get("content", "") or "",
                        "tool_calls": _extract_openai_tool_calls(message),
                        "error": None,
                    }
                except (httpx.ConnectError, httpx.ReadTimeout) as exc:
                    last_error = str(exc)
                    if attempt < self._MAX_RETRIES:
                        import random as _rng
                        jitter = _rng.uniform(0.5, 1.5)
                        backoff = self._BASE_BACKOFF * (2 ** attempt) * jitter
                        print(f"[LLM] {type(exc).__name__} retry {attempt+1}/{self._MAX_RETRIES}, wait {backoff:.1f}s")
                        await asyncio.sleep(backoff)
                        continue
                    primary_failed = True
                    break

        # ── Phase 2: SiliconFlow fallback ──
        fallback_cfg = _resolve_siliconflow_config(config)
        if fallback_cfg and primary_failed:
            print(f"[LLM] Fallback → SiliconFlow ({fallback_cfg['model_id']})")
            fb_body = dict(request_body)
            fb_body["model"] = fallback_cfg["model_id"]
            fb_url = fallback_cfg["base_url"].rstrip("/")
            fb_key = fallback_cfg["api_key"]
            try:
                async with self._semaphore:
                    client = await self._get_client()
                    response = await client.post(
                        f"{fb_url}/chat/completions",
                        headers={"Authorization": f"Bearer {fb_key}"},
                        json=fb_body,
                    )
                    if response.status_code == 200:
                        data = response.json()
                        message = data.get("choices", [{}])[0].get("message", {})
                        return {
                            "content": message.get("content", "") or "",
                            "tool_calls": _extract_openai_tool_calls(message),
                            "error": None,
                        }
                    else:
                        return {"content": "", "tool_calls": [], "error": f"主API失败: {last_error[:100]}; SF也失败: {response.status_code}"}
            except Exception as fb_exc:
                return {"content": "", "tool_calls": [], "error": f"主API: {last_error[:100]}; SF异常: {fb_exc}"}

        return {"content": "", "tool_calls": [], "error": last_error or "未知错误"}

    # ── Ollama (complete) ───────────────────────────────────────────────

    async def _chat_ollama_complete(
        self, messages, config, tools=None, tool_choice="auto"
    ) -> dict:
        base_url = config.get("base_url", "http://localhost:11434").rstrip("/")
        request_body = {"model": config["model_id"], "messages": messages, "stream": False}
        if tools:
            request_body["tools"] = tools
            request_body["tool_choice"] = tool_choice

        client = await self._get_client()
        try:
            response = await client.post(f"{base_url}/api/chat", json=request_body)
            if response.status_code != 200:
                return {"content": "", "tool_calls": [], "error": f"Ollama 不可用 (HTTP {response.status_code})"}
            data = response.json()
            message = data.get("message", {})
            return {
                "content": message.get("content", "") or "",
                "tool_calls": _extract_ollama_tool_calls(message),
                "error": None,
            }
        except httpx.ConnectError:
            return {"content": "", "tool_calls": [], "error": "无法连接 Ollama (localhost:11434)"}
        except Exception as e:
            return {"content": "", "tool_calls": [], "error": str(e)}

    # ── Anthropic (complete) ────────────────────────────────────────────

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
            request_body["tools"] = _format_anthropic_tools(tools)

        client = await self._get_client()
        try:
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
                return {"content": "", "tool_calls": [], "error": f"Anthropic API 错误 {response.status_code}: {response.text[:200]}"}
            content, tool_calls = _extract_anthropic_content(response.json())
            return {"content": content, "tool_calls": tool_calls, "error": None}
        except httpx.ConnectError:
            return {"content": "", "tool_calls": [], "error": "无法连接 Anthropic API"}
        except Exception as e:
            return {"content": "", "tool_calls": [], "error": str(e)}

    # ── OpenAI-compatible (streaming) ───────────────────────────────────

    async def _chat_openai_compatible(
        self, messages: list[dict], config: dict, stream: bool,
        tools: list[dict] = None, tool_choice: str = "auto",
    ) -> AsyncGenerator[str, None]:
        base_url = config.get("base_url", "https://api.openai.com/v1").rstrip("/")
        api_key = config.get("api_key", "")
        if not api_key:
            yield json.dumps({"error": "未配置 API Key"})
            return

        request_body = {
            "model": config["model_id"], "messages": messages,
            "stream": stream, "temperature": 0.7,
        }
        if tools:
            request_body["tools"] = _format_openai_tools(tools)
            request_body["tool_choice"] = tool_choice

        primary_failed = False
        last_error = ""

        # ── Phase 1: Primary API with concurrency gate + retry ──
        primary_ok = False
        async with self._semaphore:
            for attempt in range(self._MAX_RETRIES + 1):
                try:
                    client = await self._get_client()
                    _retrying = False
                    async with client.stream(
                        "POST",
                        f"{base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {api_key}"},
                        json=request_body,
                    ) as resp:
                        if resp.status_code != 200:
                            body = await asyncio.wait_for(resp.aread(), timeout=10.0)
                            if self._should_retry(resp.status_code) and attempt < self._MAX_RETRIES:
                                import random as _rng
                                jitter = _rng.uniform(0.5, 1.5)
                                backoff = self._BASE_BACKOFF * (2 ** attempt) * jitter
                                print(f"[LLM] {resp.status_code} retry {attempt+1}/{self._MAX_RETRIES}, wait {backoff:.1f}s")
                                await asyncio.sleep(backoff)
                                _retrying = True  # signal: continue outer for-loop
                            else:
                                last_error = f"API 错误 {resp.status_code}: {body.decode()[:200]}"
                                primary_failed = True
                        else:
                            # Success — stream chunks
                            async for line in resp.aiter_lines():
                                if not line.startswith("data: "):
                                    continue
                                data = line[6:].strip()
                                if data == "[DONE]":
                                    break
                                try:
                                    parsed = json.loads(data)
                                    delta = parsed.get("choices", [{}])[0].get("delta", {})
                                    content_text = delta.get("content", "")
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
                            primary_ok = True  # stream completed successfully
                    # After async-with exits
                    if primary_ok:
                        return  # success
                    if _retrying:
                        continue  # retry next attempt
                    if primary_failed:
                        break  # exit for-loop, go to Phase 2

                except (httpx.ConnectError, httpx.ReadTimeout) as exc:
                    last_error = str(exc)
                    if attempt < self._MAX_RETRIES:
                        import random as _rng
                        jitter = _rng.uniform(0.5, 1.5)
                        backoff = self._BASE_BACKOFF * (2 ** attempt) * jitter
                        print(f"[LLM] {type(exc).__name__} retry {attempt+1}/{self._MAX_RETRIES}, wait {backoff:.1f}s")
                        await asyncio.sleep(backoff)
                        continue
                    primary_failed = True
                    break

        # ── Phase 2: SiliconFlow fallback ──
        fallback_cfg = _resolve_siliconflow_config(config)
        if fallback_cfg and primary_failed:
            print(f"[LLM] Fallback → SiliconFlow ({fallback_cfg['model_id']})")
            fb_body = dict(request_body)
            fb_body["model"] = fallback_cfg["model_id"]
            fb_url = fallback_cfg["base_url"].rstrip("/")
            fb_key = fallback_cfg["api_key"]
            try:
                async with self._semaphore:
                    client = await self._get_client()
                    async with client.stream(
                        "POST",
                        f"{fb_url}/chat/completions",
                        headers={"Authorization": f"Bearer {fb_key}"},
                        json=fb_body,
                    ) as fb_resp:
                        if fb_resp.status_code == 200:
                            async for line in fb_resp.aiter_lines():
                                if not line.startswith("data: "):
                                    continue
                                data = line[6:].strip()
                                if data == "[DONE]":
                                    break
                                try:
                                    parsed = json.loads(data)
                                    delta = parsed.get("choices", [{}])[0].get("delta", {})
                                    content_text = delta.get("content", "")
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
                            return  # fallback success
                        else:
                            fb_body_text = await asyncio.wait_for(fb_resp.aread(), timeout=10.0)
                            yield json.dumps({"error": f"主API失败: {last_error[:100]}; SiliconFlow也失败: {fb_resp.status_code} {fb_body_text.decode()[:100]}"})
                            return
            except Exception as fb_exc:
                yield json.dumps({"error": f"主API失败: {last_error[:100]}; SiliconFlow异常: {fb_exc}"})
                return

        # No fallback available or not needed
        if primary_failed:
            yield json.dumps({"error": last_error})

    # ── Ollama (streaming) ──────────────────────────────────────────────

    async def _chat_ollama(
        self, messages: list[dict], config: dict, stream: bool,
        tools: list[dict] = None, tool_choice: str = "auto",
    ) -> AsyncGenerator[str, None]:
        base_url = config.get("base_url", "http://localhost:11434").rstrip("/")
        request_body = {"model": config["model_id"], "messages": messages, "stream": stream}
        if tools:
            request_body["tools"] = tools
            request_body["tool_choice"] = tool_choice

        client = await self._get_client()
        try:
            async with client.stream("POST", f"{base_url}/api/chat", json=request_body) as response:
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
                                        "arguments": json.dumps(
                                            tc.get("function", {}).get("arguments", {}),
                                            ensure_ascii=False,
                                        ),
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

    # ── Anthropic (streaming) ───────────────────────────────────────────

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

        request_body = {
            "model": config["model_id"], "max_tokens": 4096,
            "system": system, "messages": api_messages, "stream": stream,
        }
        if tools:
            request_body["tools"] = _format_anthropic_tools(tools)
            request_body["tool_choice"] = tool_choice

        client = await self._get_client()
        async with client.stream(
            "POST", f"{base_url}/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json=request_body,
        ) as response:
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                try:
                    parsed = json.loads(line[6:])
                    evt_type = parsed.get("type", "")
                    if evt_type == "content_block_delta":
                        delta = parsed.get("delta", {})
                        text = delta.get("text", "")
                        input_json = delta.get("partial_json", "")
                        chunk = {"content": text}
                        if input_json:
                            chunk["tool_calls_delta"] = [
                                {"index": parsed.get("index", 0), "function": {"arguments": input_json}}
                            ]
                        if text or input_json:
                            yield json.dumps(chunk, ensure_ascii=False)
                except json.JSONDecodeError:
                    pass

    # ── utility ─────────────────────────────────────────────────────────

    async def list_ollama_models(self, base_url: str = "http://localhost:11434") -> list[str]:
        """Probe Ollama for available models (short timeout, no retry)."""
        try:
            client = await self._get_client()
            resp = await client.get(f"{base_url.rstrip('/')}/api/tags", timeout=5.0)
            if resp.status_code == 200:
                data = resp.json()
                return [m["name"] for m in data.get("models", [])]
        except Exception:
            pass
        return []


llm_router = LLMRouter()
