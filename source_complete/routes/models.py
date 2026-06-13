from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.llm import llm_router
import json
import time
from config import AGENT_DIR
from schemas import (
    ModelTestConfig, ModelConfigCreate, ModelConfigUpdate,
)

router = APIRouter(prefix="/api", tags=["models"])

@router.get("/models")
async def list_models():
    ollama_models = await llm_router.list_ollama_models()
    return {"ollama_models": ollama_models, "status": "ok"}

@router.get("/models/ollama/refresh")
async def refresh_ollama():
    models = await llm_router.list_ollama_models()
    return {"models": models}

@router.post("/models/{model_id}/test")
async def test_model(model_id: str, config: ModelTestConfig | None = None):
    cfg = config or ModelTestConfig(model_id=model_id)
    result = ""
    async for chunk in llm_router.chat(
        [{"role": "user", "content": "Hi, reply with OK only."}],
        {"provider": cfg.provider, "model_id": cfg.model_id, "base_url": cfg.base_url},
    ):
        data = json.loads(chunk)
        if "content" in data:
            result += data["content"]
        elif "error" in data:
            return {"status": "error", "message": data["error"]}
    return {"status": "ok", "response": result[:100]}

@router.get("/settings")
async def get_settings():
    return {"settings": {}}

MODEL_CONFIGS_PATH = AGENT_DIR / "model_configs.json"

def _read_configs() -> list[dict]:
    if MODEL_CONFIGS_PATH.exists():
        return json.loads(MODEL_CONFIGS_PATH.read_text(encoding="utf-8"))
    return []

def _write_configs(configs: list[dict]) -> None:
    MODEL_CONFIGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_CONFIGS_PATH.write_text(json.dumps(configs, ensure_ascii=False, indent=2), encoding="utf-8")

@router.get("/models/all")
async def list_all_models():
    """返回 Ollama 本地模型 + 用户配置的云端模型"""
    ollama = await llm_router.list_ollama_models()
    configs = _read_configs()
    return {"ollama_models": ollama, "cloud_models": configs, "status": "ok"}

@router.post("/models/config")
async def add_model_config(body: ModelConfigCreate):
    configs = _read_configs()
    configs.append({
        "id": body.id or f"model_{int(time.time())}",
        "name": body.name,
        "provider": body.provider,
        "base_url": body.base_url,
        "model_id": body.model_id,
        "enabled": body.enabled,
        "is_local": body.is_local,
    })
    _write_configs(configs)
    return {"status": "ok"}

@router.put("/models/config/{model_id}")
async def update_model_config(model_id: str, body: ModelConfigUpdate):
    configs = _read_configs()
    for cfg in configs:
        if cfg.get("id") == model_id:
            updates = body.model_dump(exclude_unset=True)
            for key, val in updates.items():
                cfg[key] = val
            _write_configs(configs)
            return {"status": "ok"}
    raise HTTPException(status_code=404, detail="模型配置不存在")

@router.delete("/models/config/{model_id}")
async def delete_model_config(model_id: str):
    configs = _read_configs()
    new_configs = [c for c in configs if c.get("id") != model_id]
    if len(new_configs) == len(configs):
        raise HTTPException(status_code=404, detail="模型配置不存在")
    _write_configs(new_configs)
    return {"status": "ok"}

# health endpoint defined in main.py @app.get("/api/health")
