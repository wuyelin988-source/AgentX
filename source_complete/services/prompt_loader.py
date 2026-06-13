"""系统提示词模板加载器 — 从 data/prompts/ 外部文件加载"""

import os, json, logging
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)

# 模板目录（支持环境变量覆盖）
_PROMPTS_DIR = Path(os.getenv("PROMPTS_DIR", os.path.join(os.path.dirname(__file__), "..", "data", "prompts"))).resolve()


@lru_cache(maxsize=32)
def load_prompt(filename: str) -> str:
    """加载单个提示词模板文件（带缓存）。
    
    Args:
        filename: data/prompts/ 下的文件名，如 "craft_main.txt"
    Returns:
        文件内容字符串。文件不存在时返回空字符串并记录警告。
    """
    path = _PROMPTS_DIR / filename
    if not path.exists():
        logger.warning("Prompt template not found: %s", path)
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except Exception as e:
        logger.error("Failed to load prompt %s: %s", filename, e)
        return ""


@lru_cache(maxsize=16)
def load_json(filename: str) -> dict:
    """加载 JSON 格式的提示词配置（带缓存）。
    
    Args:
        filename: data/prompts/ 下的 JSON 文件名
    Returns:
        解析后的字典。失败时返回空字典。
    """
    text = load_prompt(filename)
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON in prompt file %s: %s", filename, e)
        return {}


def get_prompts_dir() -> Path:
    """返回当前提示词目录路径（用于前端展示或调试）。"""
    return _PROMPTS_DIR


def reload_prompts():
    """清除所有缓存，重新加载提示词（用于运行时热更新）。"""
    load_prompt.cache_clear()
    load_json.cache_clear()
    logger.info("Prompt caches cleared, will reload on next access.")


# Convenience accessors
def craft_main() -> str:
    return load_prompt("craft_main.txt")

def craft_suffix() -> str:
    return load_prompt("craft_suffix.txt")

def mode_instructions(mode: str) -> str:
    data = load_json("mode_instructions.json")
    return data.get(mode, data.get("craft", ""))

def se_mode_instructions(mode: str) -> str:
    data = load_json("se_mode_instructions.json")
    return data.get(mode, data.get("craft", ""))

def desktop_control_rules() -> str:
    return load_prompt("desktop_control_rules.txt")

def wps_skill_rules(skills_builtin_dir: str = "") -> str:
    text = load_prompt("wps_skill_rules.txt")
    if skills_builtin_dir:
        text = text.replace("{skills_builtin_dir}", skills_builtin_dir)
    return text


