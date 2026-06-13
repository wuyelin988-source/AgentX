"""
Agent X - Node.js 代码执行服务
"""
import subprocess
import os
import tempfile
import json
from logger import logger

async def execute_node(code: str, timeout: int = 30) -> dict:
    """在 Node.js 子进程中执行代码"""
    node_path = _find_node()
    if not node_path:
        return {"error": "Node.js 未安装或不在 PATH 中", "status": "error"}
    
    # Security checks
    blocked = ["child_process", "fs.promises.unlink", "fs.unlinkSync", "fs.rmdirSync", "process.exit"]
    for b in blocked:
        if b in code:
            return {"error": f"安全限制：禁止使用 {b}", "status": "error"}
    
    # Write temp file
    tmp = tempfile.NamedTemporaryFile(suffix=".mjs", mode="w", delete=False, encoding="utf-8")
    tmp.write(code)
    tmp_path = tmp.name
    tmp.close()
    
    try:
        proc = subprocess.run(
            [node_path, tmp_path],
            capture_output=True, text=True, timeout=timeout,
            cwd=tempfile.gettempdir(),
            env={**{k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH')}, "NODE_OPTIONS": "--no-warnings"},
        )
        
        return {
            "status": "completed" if proc.returncode == 0 else "error",
            "stdout": (proc.stdout or "")[-10000:],
            "stderr": (proc.stderr or "")[-5000:],
            "returncode": proc.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"error": f"执行超时（{timeout}秒）", "status": "timeout"}
    except Exception as e:
        return {"error": str(e), "status": "error"}
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

def _find_node() -> str | None:
    """查找 Node.js 可执行文件"""
    for cmd in ["node", "node.exe"]:
        try:
            proc = subprocess.run([cmd, "--version"], capture_output=True, text=True, timeout=5)
            if proc.returncode == 0:
                return cmd
        except (OSError, FileNotFoundError):
            continue
    return None

def node_version() -> dict:
    """获取 Node.js 版本"""
    node_path = _find_node()
    if not node_path:
        return {"installed": False}
    try:
        proc = subprocess.run([node_path, "--version"], capture_output=True, text=True, timeout=5)
        return {"installed": True, "version": proc.stdout.strip()}
    except (OSError, subprocess.SubprocessError):
        return {"installed": False}

# 别名：供 skill_executor 调用
async def execute_code(code: str, timeout: int = 30) -> dict:
    """Node.js 代码执行（skill_executor 兼容接口）"""
    return await execute_node(code=code, timeout=timeout)

