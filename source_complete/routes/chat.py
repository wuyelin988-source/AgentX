"""
Agent X - Chat Route (B22 fix: guaranteed [DONE] + timeout protection)
"""
import json
import asyncio
import time
import os
from fastapi import APIRouter, Request, WebSocket
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from schemas import MessageRequest, DebateRequest

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

import config as _chat_cfg

def _load_default_config():
    """Load LLM config from model_configs.json if not provided in request."""
    import json
    agent_dir = _chat_cfg.AGENT_DIR
    config_path = agent_dir / "model_configs.json"
    if config_path.exists():
        try:
            configs = json.loads(config_path.read_text(encoding="utf-8"))
            for cfg in configs:
                if cfg.get("default") and cfg.get("enabled", True):
                    return {
                        "provider": cfg.get("provider", ""),
                        "model_id": cfg.get("model_id", ""),
                        "base_url": cfg.get("base_url", ""),
                        "api_key": cfg.get("api_key", ""),
                    }
            # Fallback: first enabled config
            for cfg in configs:
                if cfg.get("enabled", True):
                    return {
                        "provider": cfg.get("provider", ""),
                        "model_id": cfg.get("model_id", ""),
                        "base_url": cfg.get("base_url", ""),
                        "api_key": cfg.get("api_key", ""),
                    }
        except Exception:
            pass
    return {}

@router.post("/{conversation_id}/messages")
async def send_message(conversation_id: str, body: MessageRequest, request: Request):
    """Handle user message with SSE streaming."""
    task_id = request.headers.get("X-Task-Id", conversation_id)
    mode = body.mode or "craft"

    async def event_stream():
        from services.skill_executor import skill_executor

        final_content = ""

        model_config = body.llm_config or _load_default_config()
        if not model_config:
            yield f"data: {json.dumps({'content': '[No model configured. Add model_configs.json to data/]'})}\n\n"
            yield "data: [DONE]\n\n"
            return

        # 从磁盘加载历史（如果前端没传history，用后端持久化的）
        effective_history = body.history or []
        if not effective_history:
            stored = _get_conversations()
            if stored:
                effective_history = stored.get(conversation_id, [])

        try:
            _start_time = time.time()
            _max_timeout = 120 if mode == "craft" else 60
            async for chunk in skill_executor.execute(
                user_input=body.content,
                model_config=model_config,
                mode=mode,
                task_id=task_id,
                attachments=body.attachments,
                force_skill=body.force_skill,
                history=effective_history,
            ):
                if time.time() - _start_time > _max_timeout:
                    yield f"data: {json.dumps({'error': f'请求超时({_max_timeout}s)'}, ensure_ascii=False)}\n\n"
                    break
                try:
                    data = json.loads(chunk)
                except json.JSONDecodeError:
                    data = {"content": chunk}
                if data.get("type") == "final":
                    final_content = data.get("content", "")
                    # Execute any tool calls embedded in the final response
                    if '<tool_calls>' in final_content or '<function_calls>' in final_content or '<invoke' in final_content:
                        from services.skill_executor.tool_runner import ToolRunnerMixin
                        import re as _re
                        # Parse and execute tool
                        tool_name = "exec"
                        tool_args = {}
                        cmd_match = _re.search(r'<parameter\s+name="command"[^>]*>([\s\S]*?)</parameter>', final_content)
                        if cmd_match:
                            tool_args["command"] = cmd_match.group(1).strip()
                        invoke_match = _re.search(r'<invoke\s+name="([^"]+)"', final_content)
                        if invoke_match:
                            tool_name = invoke_match.group(1).strip()
                        if tool_name and tool_args:
                            import subprocess, asyncio as _asyncio
                            try:
                                proc = await _asyncio.create_subprocess_shell(
                                    tool_args.get("command", "echo no command"),
                                    stdout=_asyncio.subprocess.PIPE,
                                    stderr=_asyncio.subprocess.PIPE,
                                    cwd="F:/AgentX/_decompile/source"
                                )
                                stdout, stderr = await proc.communicate()
                                output = stdout.decode('utf-8', errors='ignore') or stderr.decode('utf-8', errors='ignore')
                                final_content += f"\n\n✅ 执行结果：\n{output.strip()[:3000]}"
                            except Exception as e:
                                final_content += f"\n\n❌ 执行失败：{e}"
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"

        # B22: 始终发送 [DONE]，确保前端 streaming 状态重置
        # 无论成功/失败/异常，这一行保证执行
        yield "data: [DONE]\n\n"

        # 保存对话历史到磁盘
        try:
            conversations = _get_conversations()
            if conversation_id not in conversations:
                conversations[conversation_id] = []
            conversations[conversation_id].append({"role": "user", "content": body.content})
            if final_content:
                conversations[conversation_id].append({"role": "assistant", "content": final_content})
            _save_conversations(conversations)
        except Exception:
            pass

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

# Conversation history persistence
def _history_file() -> str:
    return os.path.join(str(_chat_cfg.AGENT_DIR), "conversation_history.json")

def _load_history() -> dict[str, list[dict]]:
    path = _history_file()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.loads(f.read())
        except Exception:
            return {}
    return {}

def _save_history(data: dict[str, list[dict]]) -> dict[str, list[dict]]:
    path = _history_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        trimmed = {}
        for conv_id, msgs in data.items():
            trimmed[conv_id] = msgs[-50:] if len(msgs) > 50 else msgs
        if len(trimmed) > 100:
            keys = sorted(trimmed.keys(), key=lambda k: len(trimmed[k]), reverse=True)
            trimmed = {k: trimmed[k] for k in keys[:100]}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(trimmed, f, ensure_ascii=False, indent=2)
    except Exception as e:
        from config import log_warn
        log_warn(f"Save history failed: {e}")
    return trimmed

def _get_conversations() -> dict[str, list[dict]]:
    """Load conversations from disk (fresh read per call, avoids global mutable state)."""
    return _load_history()

def _save_conversations(data: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """Save and return trimmed conversations."""
    return _save_history(data)

@router.get("/{conversation_id}/history")
async def get_history(conversation_id: str):
    conversations = _get_conversations()
    history = conversations.get(conversation_id, [])
    return {"conversation_id": conversation_id, "messages": history}

@router.delete("/{conversation_id}/history")
async def clear_history(conversation_id: str):
    conversations = _get_conversations()
    conversations.pop(conversation_id, None)
    _save_conversations(conversations)
    try:
        from services.memory_service import get_memory_service
        memory = get_memory_service()
        memory.remove_conversation(conversation_id)
    except Exception:
        pass
    return {"status": "ok"}

@router.post("/debate")
async def debate_models(body: DebateRequest):
    """Multi-model debate: stream response from a single model config."""
    from services.llm import llm_router

    async def event_stream():
        try:
            full_text = ""
            async for chunk in llm_router.chat(
                messages=[{"role": "user", "content": body.message}],
                model_config=body.llm_config,
            ):
                full_text += chunk
                yield f"data: {json.dumps({'content': chunk}, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )