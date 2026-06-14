"""
Agent X - pip 依赖自动安装服务
"""
import subprocess
import sys
import os
from logger import logger

async def pip_install(packages: list[str], upgrade: bool = False) -> dict:
    """在虚拟环境中安装 Python 包"""
    if not packages:
        return {"error": "未指定包名", "status": "error"}
    
    cmd = [sys.executable, "-m", "pip", "install"]
    if upgrade:
        cmd.append("--upgrade")
    cmd.extend(packages)
    
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=300,
            env={k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH')}
        )
        success = proc.returncode == 0
        
        # Extract installed package info
        installed = []
        for line in proc.stdout.split("\n"):
            if "Successfully installed" in line:
                installed = line.replace("Successfully installed", "").strip().split()
                break
        
        return {
            "status": "installed" if success else "failed",
            "packages": packages,
            "installed": installed,
            "returncode": proc.returncode,
            "stdout": proc.stdout[-1000:] if proc.stdout else "",
            "stderr": proc.stderr[-500:] if proc.stderr else "",
        }
    except subprocess.TimeoutExpired:
        return {"error": "安装超时（300秒）", "status": "timeout"}
    except Exception as e:
        return {"error": str(e), "status": "error"}

async def pip_list() -> list[dict]:
    """列出已安装的包"""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "list", "--format=json"],
            capture_output=True, text=True, timeout=30,
            env={k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH')}
        )
        if proc.returncode == 0:
            import json
            return json.loads(proc.stdout)
        return []
    except Exception:
        return []

async def pip_check(package: str) -> dict:
    """检查包是否已安装"""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "show", package],
            capture_output=True, text=True, timeout=10,
            env={k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH')}
        )
        if proc.returncode == 0:
            info = {}
            for line in proc.stdout.strip().split("\n"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    info[k.strip().lower()] = v.strip()
            return {"installed": True, "info": info}
        return {"installed": False}
    except Exception as e:
        return {"installed": False, "error": str(e)}
