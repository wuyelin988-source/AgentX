import json
import sys
import urllib.request


QUERY = "\u7ed9\u6211\u6574\u7406\u4eca\u65e5\u65b0\u95fb50\u6761"
URL = "http://127.0.0.1:18721/api/conversations/visible-window-test/messages"
TASK_ID = "visible-window-news-test"


def main() -> int:
    body = json.dumps(
        {
            "content": QUERY,
            "llm_config": {
                "provider": "deepseek",
                "model_id": "deepseek-v4-pro",
                "base_url": "https://api.deepseek.com/v1",
            },
            "mode": "craft",
            "attachments": [],
        },
        ensure_ascii=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        URL,
        data=body,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-Task-Id": TASK_ID,
        },
        method="POST",
    )

    print("=" * 80, flush=True)
    print("Agent X visible test", flush=True)
    print("MODEL: deepseek / deepseek-v4-pro", flush=True)
    print(f"QUERY: {QUERY}", flush=True)
    print("=" * 80, flush=True)

    with urllib.request.urlopen(request, timeout=180) as response:
        for raw in response:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data: "):
                continue
            payload = line[6:]
            if payload == "[DONE]":
                print("\n=== DONE ===", flush=True)
                return 0

            data = json.loads(payload)
            event_type = data.get("type")
            if event_type in ("intent", "skill_selected", "tool_started", "tool_finished"):
                print(f"\n[{event_type}] {data.get('title') or data.get('content')}", flush=True)
                if data.get("content"):
                    print(data["content"], flush=True)
                if data.get("detail"):
                    print(data["detail"], flush=True)
            elif event_type in ("final", "text"):
                content = data.get("content") or ""
                print(f"\n[FINAL] length={len(content)}", flush=True)
                print(content[:12000], flush=True)
            elif event_type in ("artifacts", "artifact"):
                artifacts = data.get("artifacts") or ([data.get("artifact")] if data.get("artifact") else [])
                print(f"\n[SOURCES] {len(artifacts)} sources, first 20:", flush=True)
                for item in artifacts[:20]:
                    print(f"- {item.get('name')}", flush=True)
            elif event_type == "stats":
                print(f"\n[STATS] {data}", flush=True)
            elif event_type == "error":
                print(f"\n[ERROR] {data.get('error')}", flush=True)
                return 1

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"\n[TEST ERROR] {exc!r}", flush=True)
        raise
