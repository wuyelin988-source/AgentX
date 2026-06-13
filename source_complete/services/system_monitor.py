"""
Agent X - 系统监控服务
实时 CPU/内存/磁盘/网络监控
"""
import os
import time
from logger import logger

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

def get_system_info() -> dict:
    """获取系统概览信息"""
    if not HAS_PSUTIL:
        return {"error": "psutil 未安装", "status": "error"}
    
    return {
        "system": {
            "platform": os.sys.platform,
            "hostname": os.getlogin() if hasattr(os, 'getlogin') else os.environ.get('USERNAME', 'unknown'),
            "cpu_count": psutil.cpu_count(logical=True),
            "cpu_count_physical": psutil.cpu_count(logical=False),
            "total_memory_gb": round(psutil.virtual_memory().total / (1024**3), 1),
        },
        "cpu_percent": psutil.cpu_percent(interval=1),
        "memory": {
            "total_gb": round(psutil.virtual_memory().total / (1024**3), 1),
            "used_gb": round(psutil.virtual_memory().used / (1024**3), 1),
            "percent": psutil.virtual_memory().percent,
        },
        "disk": _disk_info(),
        "network": _network_info(),
    }

def _disk_info() -> list[dict]:
    if not HAS_PSUTIL:
        return []
    disks = []
    for part in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(part.mountpoint)
            disks.append({
                "mountpoint": part.mountpoint,
                "device": part.device,
                "total_gb": round(usage.total / (1024**3), 1),
                "used_gb": round(usage.used / (1024**3), 1),
                "free_gb": round(usage.free / (1024**3), 1),
                "percent": usage.percent,
            })
        except (OSError, PermissionError):
            continue
    return disks

def _network_info() -> dict:
    if not HAS_PSUTIL:
        return {}
    try:
        counters = psutil.net_io_counters()
        return {
            "bytes_sent_mb": round(counters.bytes_sent / (1024**2), 1),
            "bytes_recv_mb": round(counters.bytes_recv / (1024**2), 1),
            "packets_sent": counters.packets_sent,
            "packets_recv": counters.packets_recv,
        }
    except (OSError, RuntimeError):
        return {}

def get_top_processes(n: int = 10) -> list[dict]:
    """获取 CPU/内存占用最高的进程"""
    if not HAS_PSUTIL:
        return []
    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "status"]):
        try:
            info = p.info
            procs.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu": info["cpu_percent"],
                "memory": round(info["memory_percent"] or 0, 1),
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    procs.sort(key=lambda x: x["memory"], reverse=True)
    return procs[:n]

def get_process_detail(pid: int) -> dict:
    """获取进程详细信息"""
    if not HAS_PSUTIL:
        return {"error": "psutil 未安装"}
    try:
        p = psutil.Process(pid)
        with p.oneshot():
            return {
                "pid": p.pid,
                "name": p.name(),
                "exe": p.exe(),
                "cwd": p.cwd(),
                "cpu_percent": p.cpu_percent(),
                "memory_mb": round(p.memory_info().rss / (1024**2), 1),
                "create_time": p.create_time(),
                "status": p.status(),
                "cmdline": p.cmdline()[:5] if p.cmdline() else [],
            }
    except psutil.NoSuchProcess:
        return {"error": f"进程 {pid} 不存在"}
    except Exception as e:
        return {"error": str(e)}

# async wrapper for skill_executor
async def get_system_info_async() -> dict:
    """异步版本（skill_executor 兼容接口）"""
    return get_system_info()

