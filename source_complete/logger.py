"""
Agent X Structured Logger — supports console, JSON, and file output.

Features:
- Console output with color (dev) or JSON (production)
- File rotation with size limit
- Request ID integration
- Per-module verbosity control via AGENTX_LOG_LEVEL
"""
import json
import logging
import os
import sys
from datetime import datetime, timezone


class JSONFormatter(logging.Formatter):
    """Structured JSON log formatter for production."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "module": record.module,
            "message": record.getMessage(),
        }
        if hasattr(record, "request_id"):
            log_entry["rid"] = record.request_id
        if record.exc_info and record.exc_info[0] is not None:
            log_entry["error"] = self.formatException(record.exc_info)
        return json.dumps(log_entry, ensure_ascii=False)


class ColorFormatter(logging.Formatter):
    """Colored console formatter for development."""

    _COLORS = {
        logging.DEBUG: "\033[36m",     # Cyan
        logging.INFO: "\033[32m",      # Green
        logging.WARNING: "\033[33m",    # Yellow
        logging.ERROR: "\033[31m",     # Red
        logging.CRITICAL: "\033[35m",  # Magenta
    }
    _RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        color = self._COLORS.get(record.levelno, "")
        record.levelname = f"{color}{record.levelname:8s}{self._RESET}"
        return super().format(record)


class _Logger:
    """Unified logger with structured output support."""

    def __init__(self):
        self._logger = logging.getLogger("agentx")
        self._json_mode = os.getenv("AGENTX_LOG_FORMAT", "").lower() == "json"
        self._setup_handlers()

    def _setup_handlers(self):
        if self._logger.handlers:
            return

        level_str = os.getenv("AGENTX_LOG_LEVEL", "INFO").upper()
        level = getattr(logging, level_str, logging.INFO)
        self._logger.setLevel(level)

        # Console handler
        console = logging.StreamHandler(sys.stdout)
        console.setLevel(level)
        if self._json_mode:
            console.setFormatter(JSONFormatter())
        else:
            console.setFormatter(
                ColorFormatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
            )
        self._logger.addHandler(console)

        # File handler (rotating, in agent data dir)
        try:
            from config import AGENT_DIR
            log_dir = AGENT_DIR / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file = log_dir / "agentx.log"
            from logging.handlers import RotatingFileHandler
            file_handler = RotatingFileHandler(
                log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(JSONFormatter())
            self._logger.addHandler(file_handler)
        except Exception:
            pass  # File logging is optional

    def _log(self, level: str, msg: str, *args, **kwargs):
        """Central logging method with optional file redirect."""
        file = kwargs.pop("file", None)
        if file is not None:
            print(msg, file=file)
            return
        getattr(self._logger, level)(msg, *args, **kwargs)

    def info(self, msg, *args, **kwargs):
        self._log("info", msg, *args, **kwargs)

    def error(self, msg, *args, **kwargs):
        self._log("error", msg, *args, **kwargs)

    def warning(self, msg, *args, **kwargs):
        self._log("warning", msg, *args, **kwargs)

    def debug(self, msg, *args, **kwargs):
        self._log("debug", msg, *args, **kwargs)

    def set_level(self, level: str):
        """Dynamically adjust log level at runtime."""
        self._logger.setLevel(getattr(logging, level.upper(), logging.INFO))


logger = _Logger()


def log_warn(msg: str) -> None:
    logger.warning(msg)
