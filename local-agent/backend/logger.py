"""
Agent X 结构化日志模块
统一日志配置：分级、轮转、文件输出 + 控制台
"""

import sys
import os
from pathlib import Path
from loguru import logger

# 移除默认 handler
logger.remove()

# 日志目录
LOG_DIR = Path(os.getenv("AGENT_X_LOG_DIR", Path.home() / ".local-agent" / "logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)

# 日志格式
_CONSOLE_FORMAT = (
    "<green>{time:HH:mm:ss}</green> | "
    "<level>{level:^8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>"
)

_FILE_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
    "{level:^8} | "
    "{name}:{function}:{line} | "
    "{message}"
)

# 控制台输出（开发友好）
logger.add(
    sys.stderr,
    format=_CONSOLE_FORMAT,
    level=os.getenv("AGENT_X_LOG_LEVEL", "DEBUG"),
    colorize=True,
    backtrace=True,
    diagnose=True,
)

# 文件输出（轮转 + 压缩）
logger.add(
    str(LOG_DIR / "agent_x_{time:YYYY-MM-DD}.log"),
    format=_FILE_FORMAT,
    level="DEBUG",
    rotation="10 MB",
    retention="30 days",
    compression="gz",
    enqueue=True,
)

# 错误单独文件
logger.add(
    str(LOG_DIR / "agent_x_error_{time:YYYY-MM-DD}.log"),
    format=_FILE_FORMAT,
    level="ERROR",
    rotation="10 MB",
    retention="90 days",
    compression="gz",
    enqueue=True,
)

__all__ = ["logger"]
