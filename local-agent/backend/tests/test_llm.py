"""
LLM Router unit tests - covers offline mode, provider routing
"""
import pytest
import json
from services.llm import LLMRouter

class TestLLMRouter:

    @pytest.mark.asyncio
    async def test_chat_offline_mode(self):
        router = LLMRouter()
        chunks = []
        async for chunk in router.chat(
            messages=[{"role": "user", "content": "hello"}],
            model_config={"provider": "openai", "api_key": ""},
            stream=True,
        ):
            chunks.append(chunk)
        text = "".join(chunks)
        assert len(text) > 0
        assert "离线模式" in text

    @pytest.mark.asyncio
    async def test_chat_complete_no_key(self):
        router = LLMRouter()
        result = await router.chat_complete(
            messages=[{"role": "user", "content": "hello"}],
            model_config={"provider": "openai", "api_key": ""},
        )
        assert "error" in result
        assert result["tool_calls"] == []

    @pytest.mark.asyncio
    async def test_chat_ollama_bypasses_offline(self):
        router = LLMRouter()
        chunks = []
        async for chunk in router.chat(
            messages=[{"role": "user", "content": "hi"}],
            model_config={"provider": "ollama", "api_key": "", "model_id": "test"},
            stream=True,
        ):
            chunks.append(chunk)
        text = "".join(chunks)
        assert "离线模式" not in text

    @pytest.mark.asyncio
    async def test_chat_provider_routing(self):
        router = LLMRouter()
        for provider in ["openai", "deepseek", "ollama", "anthropic"]:
            try:
                async for _ in router.chat(
                    messages=[{"role": "user", "content": "test"}],
                    model_config={"provider": provider, "api_key": "test-key", "model_id": "test"},
                    stream=True,
                ):
                    pass
            except Exception as e:
                assert "Unknown provider" not in str(e)

    def test_router_instantiation(self):
        router = LLMRouter()
        assert router is not None
        assert hasattr(router, "chat")
        assert hasattr(router, "chat_complete")
