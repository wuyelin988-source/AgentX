"""
Agent X - pip 依赖自动安装服务
"""
"""Agent X - pip 依赖自动安装服务
[B10 fix] subprocess.run -> asyncio.create_subprocess_exec 避免阻塞事件循环"""
import asyncio
import sys
import os
from logger import logger

def _clean_env():
    """构建干净的子进程环境变量"""
    return {k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH')}

async def pip_install(packages: list[str], upgrade: bool = False) -> dict:
    """在虚拟环境中安装 Python 包"""
    if not packages:
        return {"error": "未指定包名", "status": "error"}
    
    cmd = [sys.executable, "-m", "pip", "install"]
    if upgrade:
        cmd.append("--upgrade")
    cmd.extend(packages)
    
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=_clean_env(),
        )
        stdout_bytes, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=300)
        stdout = stdout_bytes.decode("utf-8", errors="replace")
        stderr = stderr_bytes.decode("utf-8", errors="replace")
        success = proc.returncode == 0
        
        # Extract installed package info
        installed = []
        for line in stdout.split("\n"):
            if "Successfully installed" in line:
                installed = line.replace("Successfully installed", "").strip().split()
                break
        
        return {
            "status": "installed" if success else "failed",
            "packages": packages,
            "installed": installed,
            "returncode": proc.returncode,
            "stdout": stdout[-1000:] if stdout else "",
            "stderr": stderr[-500:] if stderr else "",
        }
    except asyncio.TimeoutError:
        return {"error": "安装超时（300秒）", "status": "timeout"}
    except Exception as e:
        return {"error": str(e), "status": "error"}

async def pip_list() -> list[dict]:
    """列出已安装的包 (使用 asyncio 避免阻塞事件循环)"""
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "pip", "list", "--format=json",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=_clean_env(),
        )
        stdout_bytes, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=30)
        if proc.returncode == 0:
            import json
            return json.loads(stdout_bytes.decode("utf-8", errors="replace"))
        return []
    except Exception:
        return []

async def pip_check(package: str) -> dict:
    """检查包是否已安装"""
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "pip", "show", package,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=_clean_env(),
        )
        stdout_bytes, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=10)
        stdout = stdout_bytes.decode("utf-8", errors="replace")
        if proc.returncode == 0:
            info = {}
            for line in stdout.strip().split("\n"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    info[k.strip().lower()] = v.strip()
            return {"installed": True, "info": info}
        return {"installed": False}
    except Exception as e:
        return {"installed": False, "error": str(e)}
