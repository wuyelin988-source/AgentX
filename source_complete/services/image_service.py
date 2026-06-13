"""
Agent X - 图片生成与分析服务
"""
import os
import base64
import tempfile
import json
from pathlib import Path
from logger import logger

# ============================================================
# 图片生成
# ============================================================

async def generate_image(
    prompt: str,
    model: str = "dall-e-3",
    size: str = "1024x1024",
    quality: str = "standard",
    save_dir: str | None = None,
) -> dict:
    """通过 OpenAI API 生成图片"""
    try:
        import httpx
    except ImportError:
        return {"error": "httpx 未安装，请执行: pip install httpx", "status": "error"}
    
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        return {"error": "未配置 OPENAI_API_KEY 或 DASHSCOPE_API_KEY", "status": "error"}
    
    # DashScope (阿里) or OpenAI
    use_dashscope = "DASHSCOPE_API_KEY" in os.environ
    
    try:
        if use_dashscope:
            return await _dashscope_image_gen(prompt, api_key, model, size, save_dir)
        else:
            return await _openai_image_gen(prompt, api_key, model, size, quality, save_dir)
    except Exception as e:
        logger.error(f"Image generation failed: {e}")
        return {"error": str(e), "status": "error"}

async def _openai_image_gen(prompt, api_key, model, size, quality, save_dir):
    import httpx
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "prompt": prompt,
                "n": 1,
                "size": size,
                "quality": quality,
            },
        )
        resp.raise_for_status()
        data = resp.json()
    
    if data.get("data") and data["data"][0].get("url"):
        image_url = data["data"][0]["url"]
        # Download
        async with httpx.AsyncClient(timeout=60) as client:
            img_resp = await client.get(image_url)
            img_resp.raise_for_status()
        
        save_path = _save_image(img_resp.content, save_dir)
        b64 = base64.b64encode(img_resp.content).decode()
        return {
            "status": "generated",
            "url": image_url,
            "local_path": save_path,
            "base64": f"data:image/png;base64,{b64}",
            "size": len(img_resp.content),
            "model": model,
        }
    return {"error": "API 返回无图片数据", "status": "error"}

async def _dashscope_image_gen(prompt, api_key, model, size, save_dir):
    import httpx
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "X-DashScope-Async": "enable",
            },
            json={
                "model": model or "wanx-v1",
                "input": {"prompt": prompt},
                "parameters": {"size": size or "1024*1024", "n": 1},
            },
        )
        resp.raise_for_status()
        data = resp.json()
    
    task_id = data.get("output", {}).get("task_id")
    if not task_id:
        return {"error": f"DashScope 未返回 task_id: {data}", "status": "error"}
    
    # Poll for result
    import asyncio
    for _ in range(30):
        await asyncio.sleep(3)
        async with httpx.AsyncClient(timeout=30) as client:
            poll = await client.get(
                f"https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}",
                headers={"Authorization": f"Bearer {api_key}"},
            )
            poll.raise_for_status()
            result = poll.json()
        
        status = result.get("output", {}).get("task_status", "")
        if status == "SUCCEEDED":
            results = result.get("output", {}).get("results", [])
            if results and results[0].get("url"):
                img_url = results[0]["url"]
                async with httpx.AsyncClient(timeout=60) as client:
                    img_resp = await client.get(img_url)
                    img_resp.raise_for_status()
                save_path = _save_image(img_resp.content, save_dir)
                b64 = base64.b64encode(img_resp.content).decode()
                return {
                    "status": "generated",
                    "url": img_url,
                    "local_path": save_path,
                    "base64": f"data:image/png;base64,{b64}",
                    "size": len(img_resp.content),
                    "model": model or "wanx-v1",
                }
        elif status == "FAILED":
            return {"error": "DashScope 生成失败", "status": "error"}
    
    return {"error": "生成超时", "status": "timeout"}

def _save_image(content: bytes, save_dir: str | None = None) -> str:
    if not save_dir:
        save_dir = tempfile.gettempdir()
    os.makedirs(save_dir, exist_ok=True)
    path = os.path.join(save_dir, f"generated_{int(__import__('time').time())}.png")
    with open(path, "wb") as f:
        f.write(content)
    return path

# ============================================================
# 图片分析（视觉模型）
# ============================================================

async def analyze_image(
    image_path: str | None = None,
    image_base64: str | None = None,
    prompt: str = "请描述这张图片的内容。",
    model: str | None = None,
) -> dict:
    """使用视觉模型分析图片"""
    try:
        import httpx
    except ImportError:
        return {"error": "httpx 未安装", "status": "error"}
    
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        return {"error": "未配置 OPENAI_API_KEY 或 DASHSCOPE_API_KEY", "status": "error"}
    
    # Get base64 if path provided
    if image_path and not image_base64:
        if not os.path.exists(image_path):
            return {"error": f"图片不存在: {image_path}", "status": "error"}
        with open(image_path, "rb") as f:
            raw = f.read()
        ext = Path(image_path).suffix.lower()
        mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}.get(ext, "image/png")
        image_base64 = f"data:{mime};base64," + base64.b64encode(raw).decode()
    
    if not image_base64:
        return {"error": "请提供 image_path 或 image_base64", "status": "error"}
    
    use_dashscope = "DASHSCOPE_API_KEY" in os.environ
    resolved_model = model or ("qwen-vl-max" if use_dashscope else "gpt-4o")
    
    try:
        if use_dashscope:
            return await _dashscope_vl(api_key, resolved_model, image_base64, prompt)
        else:
            return await _openai_vision(api_key, resolved_model, image_base64, prompt)
    except Exception as e:
        logger.error(f"Image analysis failed: {e}")
        return {"error": str(e), "status": "error"}

async def _openai_vision(api_key, model, image_base64, prompt):
    import httpx
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": image_base64}},
                    ],
                }],
                "max_tokens": 2000,
            },
        )
        resp.raise_for_status()
        data = resp.json()
    
    content = data["choices"][0]["message"]["content"]
    return {"status": "analyzed", "description": content, "model": model}

async def _dashscope_vl(api_key, model, image_base64, prompt):
    import httpx
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": image_base64}},
                    ],
                }],
                "max_tokens": 2000,
            },
        )
        resp.raise_for_status()
        data = resp.json()
    
    content = data["choices"][0]["message"]["content"]
    return {"status": "analyzed", "description": content, "model": model}
