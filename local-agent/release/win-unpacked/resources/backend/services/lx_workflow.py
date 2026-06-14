from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import config


STAGES = [
    "lx-01-prd",
    "lx-02-design",
    "lx-03-tasks",
    "lx-04-implementation",
    "lx-05-test",
    "lx-06-review",
]


class LxWorkflow:
    def __init__(self) -> None:
        self.state_file = config.AGENT_DIR / "lx_workflow.json"

    def _load(self) -> dict[str, Any]:
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _save(self, state: dict[str, Any]) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    def is_lx_skill(self, skill_name: str | None) -> bool:
        return bool(skill_name and re.match(r"^lx-\d{2}-", skill_name))

    def checkpoint(self, skill_name: str, prompt: str, task_id: str) -> dict[str, Any]:
        state = self._load()
        stage = skill_name
        next_stage = self.next_stage(stage)
        artifacts_dir = config.WORKSPACE_DIR / "lx-workflow" / task_id
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = artifacts_dir / f"{stage}.md"
        if not artifact_path.exists():
            artifact_path.write_text(
                f"# {stage}\n\n## 用户输入\n\n{prompt.strip()}\n\n## 产物\n\n等待 AgentX 输出并完善。\n",
                encoding="utf-8",
            )
        record = {
            "current_stage": stage,
            "next_stage": next_stage,
            "artifact_path": str(artifact_path),
            "confirmed": False,
            "updated_at": time.time(),
            "task_id": task_id,
        }
        state["latest"] = record
        state.setdefault("history", []).append(record)
        self._save(state)
        return record

    def next_stage(self, stage: str) -> str | None:
        if stage not in STAGES:
            return None
        index = STAGES.index(stage)
        return STAGES[index + 1] if index + 1 < len(STAGES) else None

    def context(self) -> str:
        latest = self._load().get("latest")
        if not latest:
            return ""
        return (
            f"当前 lx 工作流阶段：{latest.get('current_stage')}\n"
            f"产物路径：{latest.get('artifact_path')}\n"
            f"下一阶段：{latest.get('next_stage') or '已到末尾'}"
        )


lx_workflow = LxWorkflow()
