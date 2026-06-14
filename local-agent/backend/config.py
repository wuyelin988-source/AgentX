import argparse
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent


def load_dotenv() -> None:
    """Load backend/.env into os.environ (does not override existing vars)."""
    env_file = BACKEND_DIR / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv()


# ===== Environment-aware configuration =====
import json as _json

APP_ENV = os.getenv("APP_ENV", "development").lower()
IS_PRODUCTION = APP_ENV == "production"
IS_STAGING = APP_ENV == "staging"
IS_DEVELOPMENT = APP_ENV == "development" or APP_ENV == "dev"

def load_env_config() -> dict:
    """Load environment-specific config file if it exists"""
    env_file = BACKEND_DIR / f"config.{APP_ENV}.json"
    if env_file.exists():
        try:
            return _json.loads(env_file.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[Config] Failed to load {env_file}: {e}")
    return {}

ENV_CONFIG = load_env_config()

# Override specific settings from env config
if ENV_CONFIG:
    for key, value in ENV_CONFIG.items():
        if isinstance(value, (int, float, str, bool)):
            os.environ.setdefault(key, str(value))

# Log current environment
print(f"[Config] Environment: {APP_ENV} (production={IS_PRODUCTION})")
print(f"[Config] Data dir: {AGENT_DIR}")


_portable_home = os.getenv("AGENT_X_HOME", "")
AGENT_DIR = Path(_portable_home) / "data" if _portable_home else Path.home() / ".local-agent"
WORKSPACE_DIR = AGENT_DIR / "workspace"
SKILLS_DIR = AGENT_DIR / "skills"
MEMORY_DIR = AGENT_DIR / "memory"
BACKEND_PORT = 18721
MAX_CRAFT_ROUNDS = int(os.getenv("MAX_CRAFT_ROUNDS", "6"))
MAX_CRAFT_SECONDS = int(os.getenv("MAX_CRAFT_SECONDS", "180"))
MAX_REPEAT_FAILURES = int(os.getenv("MAX_REPEAT_FAILURES", "2"))

def init_dirs(agent_dir: str | None = None):
    global AGENT_DIR, WORKSPACE_DIR, SKILLS_DIR, MEMORY_DIR
    if agent_dir:
        AGENT_DIR = Path(agent_dir)
        workdir_config = AGENT_DIR / "workdir.json"
        if workdir_config.exists():
            try:
                import json
                WORKSPACE_DIR = Path(json.loads(workdir_config.read_text(encoding="utf-8")).get("workDir") or WORKSPACE_DIR)
            except Exception as e:
                log_warn(f"读取 workdir.json 失败: {e}")
                WORKSPACE_DIR = AGENT_DIR / "workspace"
        else:
            WORKSPACE_DIR = AGENT_DIR / "workspace"
        SKILLS_DIR = AGENT_DIR / "skills"
        MEMORY_DIR = AGENT_DIR / "memory"
    for d in [WORKSPACE_DIR, SKILLS_DIR / "builtin", SKILLS_DIR / "community", SKILLS_DIR / "user", MEMORY_DIR]:
        d.mkdir(parents=True, exist_ok=True)


import sys as _sys
from logger import logger


def log_warn(msg: str) -> None:
    logger.info(f"[AgentX/WARN] {msg}", file=_sys.stderr)