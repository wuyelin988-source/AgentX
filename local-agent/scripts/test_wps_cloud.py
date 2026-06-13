#!/usr/bin/env python3
"""Test WPS cloud API connectivity (wps_sid + wps_docs kdocs)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

import config  # noqa: E402 — loads backend/.env

SCRIPTS = BACKEND / "skills" / "builtin" / "wps_docs" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def main() -> int:
    print("=" * 56)
    print("WPS Cloud connectivity test")
    print("=" * 56)

    sid = os.environ.get("WPS_SID") or os.environ.get("TMP_LX_UUID")
    if not sid:
        print("[FAIL] WPS_SID not set. Run: python scripts/sync_wps_from_lingxi.py")
        return 1
    print(f"[OK]   WPS_SID present ({len(sid)} chars, {sid[:10]}…)")

    try:
        from wps_http import WpsSession, _resolve_v7_base
    except ImportError as e:
        print(f"[FAIL] Import wps_http: {e}")
        return 1

    try:
        session = WpsSession(sid, base_url=_resolve_v7_base())
        resp = session.get("/v7/drives")
        code = resp.get("code", resp.get("errno"))
        if code not in (0, None) and resp.get("error"):
            print(f"[FAIL] /v7/drives: {json.dumps(resp, ensure_ascii=False)[:300]}")
            return 1
        drives = resp.get("data", resp)
        print(f"[OK]   /v7/drives API reachable")
        if isinstance(drives, dict) and "items" in drives:
            print(f"       drives count: {len(drives.get('items', []))}")
    except Exception as e:
        print(f"[FAIL] /v7/drives request: {e}")
        return 1

    try:
        import kdocs
        result = kdocs.list_latest_items(page_size=3)
        if result.get("success"):
            items = result.get("data") or []
            if isinstance(items, dict):
                items = items.get("items") or items.get("list") or []
            print(f"[OK]   kdocs.list_latest_items ({len(items) if isinstance(items, list) else 'ok'})")
        else:
            print(f"[WARN] kdocs.list_latest_items: {result.get('error') or result.get('message')}")
    except Exception as e:
        print(f"[WARN] kdocs module: {e}")

    print("=" * 56)
    print("[PASS] WPS cloud basic connectivity")
    return 0


if __name__ == "__main__":
    sys.exit(main())
