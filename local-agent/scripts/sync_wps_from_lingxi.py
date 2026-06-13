#!/usr/bin/env python3
"""Sync WPS_SID from local WPS client logs into backend/.env."""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path

SID_PATTERN = re.compile(r"V02SID[A-Za-z0-9]+")
ENV_KEYS = ("WPS_SID", "TMP_LX_UUID", "WPS_API_BASE")


def find_lingxi_roaming() -> Path | None:
    appdata = Path(os.environ.get("APPDATA", ""))
    if not appdata.is_dir():
        return None
    for item in appdata.iterdir():
        if item.is_dir() and item.name.startswith("WPS"):
            return item
    return None


def extract_sid_from_logs(lingxi_dir: Path) -> str | None:
    logs_dir = lingxi_dir / "logs" / "app"
    if not logs_dir.is_dir():
        return None
    candidates: list[tuple[float, str]] = []
    for log_file in logs_dir.glob("app.*.log"):
        try:
            text = log_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for match in SID_PATTERN.findall(text):
            candidates.append((log_file.stat().st_mtime, match))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    # Prefer longest sid at same recency window
    best_mtime = candidates[0][0]
    recent = [s for m, s in candidates if m >= best_mtime - 1]
    return max(recent, key=len)


def update_env_file(env_path: Path, sid: str) -> None:
    lines: list[str] = []
    if env_path.is_file():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    values = {
        "WPS_SID": sid,
        "TMP_LX_UUID": sid,
        "WPS_API_BASE": "https://api.wps.cn",
    }
    present = {k: False for k in values}

    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            out.append(line)
            continue
        key, _, _ = stripped.partition("=")
        key = key.strip()
        if key in values:
            out.append(f"{key}={values[key]}")
            present[key] = True
        else:
            out.append(line)

    if not any(line.strip() for line in out):
        out.append("# Auto-synced from WPS client")
        out.append(f"# Updated: {datetime.now().isoformat(timespec='seconds')}")
    else:
        out.append("")
        out.append(f"# WPS sync: {datetime.now().isoformat(timespec='seconds')}")

    for key, val in values.items():
        if not present[key]:
            out.append(f"{key}={val}")

    env_path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")


def main() -> int:
    lingxi = find_lingxi_roaming()
    if not lingxi:
        print("[错误] 未找到 WPS 客户端数据目录")
        return 1

    sid = extract_sid_from_logs(lingxi)
    if not sid:
        print("[错误] 日志中未找到 wps_sid，请先在本机打开 WPS 客户端并登录一次")
        return 1

    backend = Path(__file__).resolve().parents[1] / "backend"
    env_path = backend / ".env"
    update_env_file(env_path, sid)

    print(f"[成功] 已写入 {env_path}")
    print(f"  WPS_SID / TMP_LX_UUID = {sid[:12]}… ({len(sid)} chars)")
    print("  请重启 Agent X (start.bat) 使后端加载新凭证")
    return 0


if __name__ == "__main__":
    sys.exit(main())
