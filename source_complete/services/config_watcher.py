"""
Agent X - 配置文件热重载监视器

监听 data/prompts/ 目录变更，自动重新加载提示词模板和工具定义。
"""

from __future__ import annotations

import os
import time
import threading
from pathlib import Path
from typing import Callable

from logger import logger


class ConfigWatcher:
    """监视指定目录的文件变更，触发回调。"""

    def __init__(
        self,
        watch_dir: str | Path,
        callback: Callable[[str], None],
        interval: float = 5.0,
        extensions: tuple[str, ...] = (".txt", ".json", ".yaml", ".yml", ".toml"),
    ):
        self._dir = Path(watch_dir)
        self._callback = callback
        self._interval = interval
        self._extensions = extensions
        self._mtimes: dict[str, float] = {}
        self._running = False
        self._thread: threading.Thread | None = None

    def _snapshot(self) -> dict[str, float]:
        """记录目录中所有匹配文件的修改时间。"""
        mtimes: dict[str, float] = {}
        if not self._dir.is_dir():
            return mtimes
        for f in self._dir.rglob("*"):
            if f.is_file() and f.suffix.lower() in self._extensions:
                try:
                    mtimes[str(f)] = f.stat().st_mtime
                except OSError:
                    pass
        return mtimes

    def _check(self) -> list[str]:
        """比较当前快照与上次快照，返回变更文件列表。"""
        current = self._snapshot()
        changed: list[str] = []
        for path, mtime in current.items():
            old_mtime = self._mtimes.get(path)
            if old_mtime is None or mtime > old_mtime:
                changed.append(path)
        # 检测删除的文件
        for path in self._mtimes:
            if path not in current:
                changed.append(path)
        self._mtimes = current
        return changed

    def _loop(self) -> None:
        """轮询循环。"""
        logger.info("[ConfigWatcher] Started watching %s (interval=%.1fs)", self._dir, self._interval)
        self._mtimes = self._snapshot()
        while self._running:
            try:
                changed = self._check()
                if changed:
                    logger.info("[ConfigWatcher] %d file(s) changed: %s", len(changed), changed)
                    for path in changed:
                        try:
                            self._callback(path)
                        except Exception as e:
                            logger.error("[ConfigWatcher] Callback error for %s: %s", path, e)
                    # 触发 reload
                    try:
                        from services.prompt_loader import reload_prompts
                        reload_prompts()
                        logger.info("[ConfigWatcher] Prompts reloaded successfully")
                    except Exception as e:
                        logger.error("[ConfigWatcher] Reload error: %s", e)
            except Exception as e:
                logger.error("[ConfigWatcher] Loop error: %s", e)
            time.sleep(self._interval)
        logger.info("[ConfigWatcher] Stopped")

    def start(self) -> None:
        """启动后台监视线程。"""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="config-watcher")
        self._thread.start()

    def stop(self) -> None:
        """停止监视线程。"""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=self._interval * 2)
            self._thread = None


# 全局实例
_watcher: ConfigWatcher | None = None


def start_config_watcher(prompts_dir: str | Path | None = None) -> None:
    """启动配置文件热重载监视器。"""
    global _watcher
    if _watcher is not None:
        return
    if prompts_dir is None:
        # 默认监视 data/prompts/
        base = Path(__file__).parent
        prompts_dir = base / "data" / "prompts"
    _watcher = ConfigWatcher(
        watch_dir=prompts_dir,
        callback=lambda path: logger.info("[ConfigWatcher] Changed: %s", path),
    )
    _watcher.start()


def stop_config_watcher() -> None:
    """停止配置文件热重载监视器。"""
    global _watcher
    if _watcher is not None:
        _watcher.stop()
        _watcher = None
