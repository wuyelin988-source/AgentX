#!/usr/bin/env python3
"""Test DeepSeek cloud model connectivity."""
import sqlite3
import sys
from pathlib import Path

import httpx

DB = Path.home() / ".local-agent" / "agent.db"
KEY = Path.home() / ".local-agent" / "keys" / "deepseek.txt"


def main() -> int:
    if not DB.exists():
        print("DB: 未找到", DB)
        return 1

    row = sqlite3.connect(DB).execute(
        "SELECT name, provider, base_url, model_id, enabled FROM model_configs WHERE id='deepseek-cloud'"
    ).fetchone()
    print("DB:", row)

    if not KEY.exists():
        print("API Key: 未配置 (请在设置里添加 DeepSeek Key)")
        return 1

    api_key = KEY.read_text(encoding="utf-8").strip()
    if len(api_key) < 10:
        print("API Key: 无效 (文件为空)")
        return 1

    print("API Key: 已配置")
    _, _, base_url, model_id, enabled = row
    print(f"测试模型: {model_id} @ {base_url}")

    try:
        r = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model_id,
                "messages": [{"role": "user", "content": "只回复OK"}],
                "stream": False,
                "max_tokens": 16,
            },
            timeout=60,
        )
        print("HTTP", r.status_code)
        if r.status_code == 200:
            content = r.json()["choices"][0]["message"]["content"]
            print("模型响应:", content[:80])
            print("结论: 连接成功 ✅")
            return 0
        print("错误:", r.text[:400])
        print("结论: 连接失败 ❌")
        return 1
    except Exception as e:
        print("异常:", e)
        print("结论: 连接失败 ❌")
        return 1


if __name__ == "__main__":
    sys.exit(main())
