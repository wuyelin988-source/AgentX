from fastapi import APIRouter, HTTPException
from services.skill_loader import skill_loader

router = APIRouter(prefix="/api/skills", tags=["skills"])

# 内置工具列表（固定，与 agent_loop.py 保持同步）
_BUILTIN_TOOLS = [
    {"name": "python_exec", "description": "在 Python 沙箱中执行代码，适合数据处理、文件操作、可视化等", "source": "builtin"},
    {"name": "read_file", "description": "读取文件内容，支持 txt/py/md/json/csv 等文本文件", "source": "builtin"},
    {"name": "write_file", "description": "将内容写入文件，支持覆盖或追加模式", "source": "builtin"},
    {"name": "list_files", "description": "递归列出目录下的文件列表", "source": "builtin"},
    {"name": "search_web", "description": "通过 DuckDuckGo 搜索网络信息", "source": "builtin"},
    {"name": "powershell_exec", "description": "执行 Windows PowerShell 命令，用于本机桌面排障、系统设置等", "source": "builtin"},
    {"name": "generate_image", "description": "通过 AI 生成图片，需要 OPENAI_API_KEY", "source": "builtin"},
    {"name": "speech_to_text", "description": "将音频文件转为文字，支持 mp3/wav/m4a", "source": "builtin"},
    {"name": "text_to_speech", "description": "将文字转为语音，需要 OPENAI_API_KEY 或本地 pyttsx3", "source": "builtin"},
    {"name": "get_memory", "description": "查找本地记忆和用户画像，用于跨对话记忆召回", "source": "builtin"},
    {"name": "write_memory", "description": "将重要信息写入本地记忆，供跨对话长期使用", "source": "builtin"},
    {"name": "desktop_action", "description": "桌面自动化操作：鼠标点击/移动、键盘输入、窗口管理、截图OCR等", "source": "builtin"},
    {"name": "browser_navigate", "description": "通过浏览器打开网页并获取页面内容", "source": "builtin"},
    {"name": "browser_click", "description": "在浏览器页面中点击指定CSS选择器对应的元素", "source": "builtin"},
    {"name": "browser_screenshot", "description": "截取浏览器当前页面的屏幕截图", "source": "builtin"},
    {"name": "pip_install", "description": "在 Python 虚拟环境中安装缺失的依赖包", "source": "builtin"},
    {"name": "safe_delete", "description": "安全删除文件或目录（移入回收站，不永久删除）", "source": "builtin"},
    {"name": "classified_search", "description": "分类网络搜索，支持 finance/law/medical/tax/news 等", "source": "builtin"},
    {"name": "ask_user_question", "description": "向用户提问并等待确认，用于删除/覆盖等不可逆操作前授权", "source": "builtin"},
    {"name": "node_exec", "description": "在 Node.js 沙箱中执行 JavaScript 代码", "source": "builtin"},
    {"name": "system_info", "description": "获取当前系统资源使用情况：CPU、内存、磁盘、网络、进程列表", "source": "builtin"},
    {"name": "view_image", "description": "分析本地图片文件的内容，支持 png/jpg/jpeg/gif/bmp/webp/tiff", "source": "builtin"},
]


@router.get("")
async def list_skills():
    """返回所有可用技能（文件技能 + 内置工具）"""
    file_skills = skill_loader.list_skills()
    return {
        "skills": file_skills,
        "builtin_tools": _BUILTIN_TOOLS,
    }


@router.get("/{name}")
async def get_skill(name: str):
    skill = skill_loader.load_skill(name)
    if not skill:
        raise HTTPException(status_code=404, detail="技能不存在")
    return skill


@router.delete("/{name}")
async def delete_skill(name: str):
    deleted = skill_loader.delete_skill(name)
    if not deleted:
        raise HTTPException(status_code=404, detail="技能不存在，或内置技能不可删除")
    return {"ok": True}


@router.post("/install")
async def install_skill(body: dict):
    """安装技能包（zip 或目录）"""
    source_path = (body.get("source_path") or "").strip()
    if not source_path:
        raise HTTPException(status_code=400, detail="请提供技能 zip 或目录路径")
    try:
        skill = skill_loader.install_skill(source_path, body.get("target_source") or "user")
        return {"ok": True, "skill": skill}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"安装技能失败：{exc}")


@router.post("/upload")
async def upload_skill_to_cloud(name: str, source: str = "user"):
    """将本地技能上传/同步到云端

    云端同步：
    - upload: 打包技能目录上传到云端，云端不存在则新建，已存在则覆盖
    - delete: 从云端和本地同时移除
    """
    try:
        result = skill_loader.upload_skill(name, source)
        if result.get("error"):
            return {"ok": False, "error": result["error"]}
        return {"ok": True, "skill": name, "action": "uploaded"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload-batch")
async def upload_skills_batch(names: list[str]):
    """批量上传技能到云端"""
    results = []
    for name in names:
        try:
            result = skill_loader.upload_skill(name, "user")
            results.append({"name": name, "ok": not result.get("error"), "error": result.get("error")})
        except Exception as e:
            results.append({"name": name, "ok": False, "error": str(e)})
    return {"results": results}


@router.delete("/cloud/{name}")
async def delete_skill_from_cloud(name: str):
    """从云端和本地同时移除技能"""
    try:
        result = skill_loader.delete_skill_cloud(name)
        if result.get("error"):
            return {"ok": False, "error": result["error"]}
        return {"ok": True, "skill": name, "action": "deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cloud/status")
async def cloud_sync_status():
    """检查云端同步状态"""
    try:
        status = skill_loader.get_cloud_status()
        return status
    except Exception as e:
        return {"connected": False, "error": str(e)}
