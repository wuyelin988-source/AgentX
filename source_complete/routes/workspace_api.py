"""工作区文件读取 API 路由"""
from fastapi import APIRouter, HTTPException
import config as _cfg
from pathlib import Path as _Path

router = APIRouter(prefix="/api/workspace", tags=["workspace"])

@router.get("/read")
async def workspace_read(path: str):
    """读取工作区文件内容，供浏览器模式下 PreviewArea 使用"""
    import config as _cfg
    from pathlib import Path as _Path
    file_path = _Path(path)
    try:
        file_path = file_path.resolve()
        workspace = _Path(str(_cfg.WORKSPACE_DIR)).resolve()
        if not str(file_path).startswith(str(workspace)):
            raise HTTPException(status_code=403, detail="文件路径不在工作区内")
    except Exception:
        raise HTTPException(status_code=400, detail="无效的文件路径")
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    try:
        content = file_path.read_text(encoding="utf-8", errors="replace")
        return {"content": content, "path": str(file_path), "size": file_path.stat().st_size}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取失败: {e}")
