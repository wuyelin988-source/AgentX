from __future__ import annotations

import argparse
import asyncio
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Callable


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))


class CheckFailed(RuntimeError):
    pass


def _ok(name: str, detail: str = "") -> None:
    suffix = f" - {detail}" if detail else ""
    print(f"[PASS] {name}{suffix}")


def _fail(name: str, exc: BaseException) -> None:
    print(f"[FAIL] {name} - {exc}")


def _changed_backend_files() -> list[Path]:
    files = [
        BACKEND / "main.py",
        BACKEND / "services" / "agent_loop.py",
        BACKEND / "services" / "browser_runtime.py",
        BACKEND / "services" / "cron_scheduler.py",
        BACKEND / "services" / "knowledge_base.py",
        BACKEND / "services" / "lx_workflow.py",
        BACKEND / "services" / "memory_service.py",
        BACKEND / "services" / "sandbox.py",
        BACKEND / "services" / "skill_executor.py",
        BACKEND / "services" / "skill_loader.py",
    ]
    return [path for path in files if path.exists()]


def check_py_compile() -> None:
    for path in _changed_backend_files():
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    _ok("python_syntax", f"{len(_changed_backend_files())} files")


def check_runtime_preflight() -> None:
    python_version = sys.version_info
    if python_version < (3, 10):
        raise CheckFailed(f"Python 3.10+ is required, got {sys.version.split()[0]}")

    import fastapi  # noqa: F401
    import uvicorn  # noqa: F401
    import requests  # noqa: F401

    if not (ROOT / "node_modules").exists():
        raise CheckFailed("node_modules is missing; run npm install before packaging")

    # 构建干净PATH，排除灵犀node-bin-wrappers
    _clean_path = ";".join(
        p for p in os.environ.get("PATH", "").split(";")
        if "WPS 灵犀\\node-bin-wrappers" not in p
    )
    _clean_env = {**os.environ, "PATH": _clean_path}
    _clean_env.pop("PYTHONHOME", None)
    node = shutil.which("node", path=_clean_env.get("PATH"))
    npm = shutil.which("npm", path=_clean_env.get("PATH"))
    if not node or not npm:
        raise CheckFailed("node and npm must be available in PATH")

    try:
        result = subprocess.run([node, "--version"], capture_output=True, text=True, check=True, env=_clean_env)
    except Exception as exc:
        raise CheckFailed(f"node --version failed: {exc}") from exc

    _ok("runtime_preflight", f"python={sys.version.split()[0]} node={result.stdout.strip()}")


def check_memory() -> None:
    import config
    from services.memory_service import get_memory_service

    config.init_dirs()
    memory = get_memory_service()
    original = memory.get_user_profile()
    probe = original.rstrip() + "\n# automation-probe\n"
    path = memory.update_user_profile(probe)
    if not Path(path).exists():
        raise CheckFailed("USER.md was not written")
    ctx = memory.build_context("automation-probe")
    if "automation-probe" not in ctx:
        raise CheckFailed("USER.md was not injected into memory context")
    memory.update_user_profile(original)
    _ok("memory", "USER.md read/write/context")


def check_cron() -> None:
    import config
    from services.cron_scheduler import cron_scheduler

    config.init_dirs()
    tasks_file = config.AGENT_DIR / "automation_cron_tasks.json"
    cron_scheduler.cron_jobs.clear()
    cron_scheduler.onetime_jobs.clear()
    cron_scheduler.load_from_file(str(tasks_file))
    cron_scheduler.add_cron("automation_probe", "*/1 * * * *", "automation prompt")
    jobs = cron_scheduler.list_jobs()
    if not any(job["id"] == "automation_probe" for job in jobs):
        raise CheckFailed("cron job was not listed")
    cron_scheduler.remove("automation_probe")
    if any(job["id"] == "automation_probe" for job in cron_scheduler.list_jobs()):
        raise CheckFailed("cron job was not removed")
    tasks_file.unlink(missing_ok=True)
    _ok("cron", "create/list/remove")


def check_skill_install() -> None:
    import config
    from services.skill_loader import skill_loader

    config.init_dirs()
    temp_dir = Path(tempfile.mkdtemp(prefix="agentx-skill-verify-"))
    try:
        skill_dir = temp_dir / "automation-skill"
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(
            "---\nname: automation-skill\ndescription: automation verify skill\n---\n# Automation Skill\n",
            encoding="utf-8",
        )
        package = temp_dir / "automation-skill.zip"
        with zipfile.ZipFile(package, "w") as zf:
            zf.write(skill_dir / "SKILL.md", "automation-skill/SKILL.md")
        installed = skill_loader.install_skill(str(package))
        if installed.get("name") != "automation-skill":
            raise CheckFailed(f"unexpected installed skill: {installed}")
        if not skill_loader.load_skill("automation-skill"):
            raise CheckFailed("installed skill could not be loaded")
        if not skill_loader.delete_skill("automation-skill"):
            raise CheckFailed("installed skill could not be deleted")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    _ok("skill_install", "zip install/load/delete")


def check_security_regression() -> None:
    import config
    from services.sandbox import _check_dangerous_patterns, execute_code
    from services.skill_loader import skill_loader

    config.init_dirs()
    dangerous = [
        "import os\nos.system('echo bad')",
        "eval('1+1')",
        "__import__('subprocess')",
        "import socket\nsocket.socket()",
    ]
    for code in dangerous:
        reason = _check_dangerous_patterns(code)
        if reason is None:
            result = asyncio.run(execute_code(code, timeout=2))
            if not result.get('blocked') and result.get('returncode', 0) != -1:
                raise CheckFailed(f"dangerous code was not blocked: {code}")

    temp_dir = Path(tempfile.mkdtemp(prefix="agentx-security-verify-"))
    try:
        traversal_zip = temp_dir / "traversal.zip"
        with zipfile.ZipFile(traversal_zip, "w") as zf:
            zf.writestr("../evil/SKILL.md", "---\nname: evil\n---\n# Evil\n")
        try:
            skill_loader.install_skill(str(traversal_zip))
            raise CheckFailed("path traversal skill package was installed")
        except ValueError:
            pass

        invalid_zip = temp_dir / "invalid.zip"
        with zipfile.ZipFile(invalid_zip, "w") as zf:
            zf.writestr("README.md", "no skill")
        try:
            skill_loader.install_skill(str(invalid_zip))
            raise CheckFailed("package without SKILL.md was installed")
        except ValueError:
            pass

        if (config.SKILLS_DIR / "user" / "evil").exists():
            raise CheckFailed("invalid skill package left residual directory")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    _ok("security", "sandbox blocks + invalid skill packages")


def check_lx_workflow() -> None:
    import config
    from services.lx_workflow import lx_workflow

    config.init_dirs()
    record = lx_workflow.checkpoint("lx-01-prd", "automation feature", "automation_task")
    artifact = Path(record["artifact_path"])
    if not artifact.exists():
        raise CheckFailed("lx artifact placeholder was not created")
    if record.get("next_stage") != "lx-02-design":
        raise CheckFailed(f"unexpected next stage: {record}")
    if "lx-01-prd" not in lx_workflow.context():
        raise CheckFailed("lx workflow context did not include current stage")
    _ok("lx_workflow", "checkpoint/context")


def check_wps_status() -> None:
    import main

    status = asyncio.run(main.wps_status())
    required = {"ok", "credential", "api_ok", "reason", "message"}
    missing = required - set(status)
    if missing:
        raise CheckFailed(f"missing WPS status fields: {sorted(missing)}")
    _ok("wps_status", f"reason={status.get('reason')}")


def check_diagnostics() -> None:
    import main

    data = asyncio.run(main.diagnostics())
    if not data.get("ok"):
        raise CheckFailed(f"diagnostics overall failed: {data}")
    checks = data.get("checks") or {}
    for name in ["backend", "python", "workspace", "skills", "memory", "cron", "wps", "browser"]:
        if name not in checks:
            raise CheckFailed(f"diagnostics missing check: {name}")
    _ok("diagnostics", f"{len(checks)} checks")


def check_browser_smoke() -> None:
    import config
    import services.skill_loader  # noqa: F401 - sync builtin skills
    from services.browser_runtime import get_cdp_endpoint

    config.init_dirs()
    endpoint = get_cdp_endpoint()
    os.environ["MUSA_CDP_ENDPOINT"] = endpoint
    os.environ["SKILL_PATH"] = str(config.SKILLS_DIR / "builtin")
    sys.path.insert(0, str(config.SKILLS_DIR / "builtin" / "browser" / "scripts"))
    import browser  # type: ignore

    output = browser.navigate("https://example.com")
    if "Example Domain" not in output:
        raise CheckFailed("browser did not return Example Domain snapshot")
    _ok("browser", "example.com title/snapshot")


def run_check(name: str, fn: Callable[[], None]) -> bool:
    started = time.time()
    try:
        fn()
        print(f"[TIME] {name} {time.time() - started:.2f}s")
        return True
    except Exception as exc:
        _fail(name, exc)
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="AgentX automation verification")
    parser.add_argument("--with-browser", action="store_true", help="Run real Chrome/Edge browser E2E")
    args = parser.parse_args()

    checks: list[tuple[str, Callable[[], None]]] = [
        ("runtime_preflight", check_runtime_preflight),
        ("py_compile", check_py_compile),
        ("memory", check_memory),
        ("cron", check_cron),
        ("skill_install", check_skill_install),
        ("security", check_security_regression),
        ("lx_workflow", check_lx_workflow),
        ("wps_status", check_wps_status),
        ("diagnostics", check_diagnostics),
    ]
    if args.with_browser:
        checks.append(("browser", check_browser_smoke))

    passed = 0
    for name, fn in checks:
        if run_check(name, fn):
            passed += 1

    total = len(checks)
    print(json.dumps({"passed": passed, "total": total, "ok": passed == total}, ensure_ascii=False))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
