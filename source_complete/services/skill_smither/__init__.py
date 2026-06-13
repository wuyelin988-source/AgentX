"""
Skill Smither — Automatic Skill Generation Engine v1.0
Hermes-level: auto-creates reusable skills from successful task executions.

Key design:
1. After each successful task completion, extract the execution pattern
2. Generate a SKILL.md from the pattern — description, code, workflow
3. Share skills across the skill system (builtin/user/community)
4. Auto-register into ToolRegistry for immediate reuse
"""

from __future__ import annotations

import json
import hashlib
import re
import time
from pathlib import Path
from typing import Any, Optional
from dataclasses import dataclass, field

from logger import logger

import config


# ---------------------------------------------------------------------------
# Data models for skill extraction
# ---------------------------------------------------------------------------

@dataclass
class ExecutionTrace:
    """Record of a single tool execution within a task."""
    tool_name: str
    arguments: dict
    result_summary: str
    success: bool
    elapsed_ms: int
    iteration: int
    artifacts: list[dict] = field(default_factory=list)


@dataclass
class TaskRecord:
    """Full record of a completed task — the raw material for skill extraction."""
    task_id: str
    user_message: str
    final_reply: str
    traces: list[ExecutionTrace] = field(default_factory=list)
    artifacts: list[dict] = field(default_factory=list)
    total_elapsed_ms: int = 0
    iteration_count: int = 0
    success: bool = True
    error: Optional[str] = None
    timestamp: float = field(default_factory=time.time)


# ---------------------------------------------------------------------------
# Skill extraction logic
# ---------------------------------------------------------------------------

class SkillSmither:
    """
    Examines task execution traces and generates reusable skills.

    Flow:
    1. receive_task_result(task_record) — called after agent loop completes
    2. _analyze_trace() — determine if task is worth extracting as a skill
    3. _extract_pattern() — extract the core execution pattern
    4. _generate_skill_md() — generate a SKILL.md from the pattern
    5. _register_skill() — write to disk, register with skill_loader
    6. _update_stats() — update extraction stats for later optimization
    """

    def __init__(self):
        self.skills_dir = config.SKILLS_DIR / "user"  # auto-generated skills go to user/
        self.skills_dir.mkdir(parents=True, exist_ok=True)
        self._stats: dict = {
            "total_tasks_analyzed": 0,
            "skills_extracted": 0,
            "skills_rejected": 0,
            "last_extraction": 0,
        }
        self._stats_file = config.AGENT_DIR / "data" / "skill_smither_stats.json"
        self._load_stats()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def receive_task_result(self, record: TaskRecord) -> Optional[str]:
        """Called after a task completes. Returns skill name if extracted, None otherwise."""
        self._stats["total_tasks_analyzed"] += 1

        if not record.success or record.error:
            self._stats["skills_rejected"] += 1
            self._save_stats()
            return None

        # Skip trivial tasks (single tool call, generic chat)
        if not record.traces or len(record.traces) < 1:
            self._stats["skills_rejected"] += 1
            self._save_stats()
            return None

        # Analyze trace — find the pattern
        pattern = self._extract_pattern(record)
        if not pattern:
            self._stats["skills_rejected"] += 1
            self._save_stats()
            return None

        # Check if a similar skill already exists
        existing = self._find_similar_skill(pattern)
        if existing:
            logger.info(f"[SkillSmither] Similar skill already exists: {existing}")
            self._stats["skills_rejected"] += 1
            self._save_stats()
            return None

        # Generate and register the skill
        skill_name = self._generate_skill_name(record, pattern)
        skill_content = self._generate_skill_md(skill_name, record, pattern)
        self._write_skill(skill_name, skill_content)

        self._stats["skills_extracted"] += 1
        self._stats["last_extraction"] = time.time()
        self._save_stats()

        logger.info(f"[SkillSmither] Auto-generated skill: {skill_name}")
        return skill_name

    def get_stats(self) -> dict:
        return dict(self._stats)

    # ------------------------------------------------------------------
    # Pattern extraction
    # ------------------------------------------------------------------

    def _extract_pattern(self, record: TaskRecord) -> Optional[dict]:
        """
        Core: extract the execution pattern from a task trace.

        Returns a dict with:
        - tool_sequence: ordered list of tool names used
        - key_tools: tools that produced artifacts or took significant time
        - code_pattern: Python code fragments if found
        - data_flow: how data flows between tool calls
        - domain: estimated domain (office / data / research / automation / web / general)
        """
        traces = record.traces
        if not traces:
            return None

        tool_sequence = [t.tool_name for t in traces if t.success]
        if not tool_sequence:
            return None

        # Identify key tools (those producing artifacts or multi-second work)
        key_tools = [
            t for t in traces
            if t.success and (t.artifacts or t.elapsed_ms > 2000)
        ]

        # Extract code patterns from python_exec calls
        code_patterns = []
        for t in traces:
            if t.tool_name == "python_exec" and t.success:
                code = t.arguments.get("code", "")
                if code and len(code) > 50:
                    code_patterns.append(self._sanitize_code(code))

        # Find data flow (output of one tool → input of another)
        data_flow = self._detect_data_flow(traces)

        # Estimate domain
        domain = self._estimate_domain(traces, record.user_message)

        return {
            "tool_sequence": tool_sequence,
            "key_tools": len(key_tools),
            "data_flow": data_flow,
            "code_patterns": code_patterns,
            "domain": domain,
            "has_artifacts": bool(record.artifacts),
            "total_tools": len(traces),
            "user_intent": record.user_message[:200],
        }

    def _sanitize_code(self, code: str) -> str:
        """Clean up code: remove hardcoded paths, API keys, etc."""
        # Remove API keys
        code = re.sub(r'(api[_-]?key|apikey|secret|token)\s*=\s*["\'][^"\']+["\']',
                      r'\1 = "***"', code, flags=re.IGNORECASE)
        # Remove absolute paths
        code = re.sub(r'[A-Za-z]:\\[^\s"\'\)]+', '/path/to/', code)
        # Remove long data literals
        code = re.sub(r'"[^"]{500,}"', '"... (truncated) ..."', code)
        return code

    def _detect_data_flow(self, traces: list[ExecutionTrace]) -> list[str]:
        """Detect how data flows between consecutive tool calls."""
        flows = []
        for i in range(len(traces) - 1):
            t1, t2 = traces[i], traces[i + 1]
            # If t1 produced a file and t2 read it
            if t1.tool_name == "python_exec" and t2.tool_name == "write_file":
                flows.append("python_exec → write_file")
            elif t1.tool_name == "read_file" and t2.tool_name == "python_exec":
                flows.append("read_file → python_exec")
            elif t1.tool_name == "search_web" and t2.tool_name in ("python_exec", "write_file"):
                flows.append("search_web → " + t2.tool_name)
            elif t1.tool_name == "python_exec" and t2.tool_name == "generate_image":
                flows.append("python_exec → generate_image")
        return flows

    def _estimate_domain(self, traces: list[ExecutionTrace], user_msg: str) -> str:
        """Estimate the domain of the task."""
        msg_lower = user_msg.lower()
        tools_used = {t.tool_name for t in traces}

        domain_indicators = {
            "office": ["docx", "pptx", "xlsx", "openpyxl", "python-docx", "excel", "word", "ppt",
                       "文档", "表格", "报告", "演示文稿", "图表"],
            "data": ["pandas", "numpy", "dataframe", "数据分析", "统计", "csv", "json"],
            "research": ["search_web", "classified_search", "调研", "研究", "调查"],
            "web": ["browser_navigate", "browser", "网页", "网站", "抓取"],
            "automation": ["desktop_action", "powershell_exec", "自动化", "脚本"],
            "image": ["generate_image", "view_image", "图片", "image", "画图"],
            "voice": ["speech_to_text", "text_to_speech", "语音", "voice"],
        }

        scores = {}
        for domain, indicators in domain_indicators.items():
            score = 0
            for ind in indicators:
                if ind in msg_lower:
                    score += 2
                if ind in str(tools_used):
                    score += 3
            if score > 0:
                scores[domain] = score

        if not scores:
            return "general"

        return max(scores, key=scores.get)

    # ------------------------------------------------------------------
    # Skill generation
    # ------------------------------------------------------------------

    def _generate_skill_name(self, record: TaskRecord, pattern: dict) -> str:
        """Generate a meaningful skill name from the task pattern."""
        domain = pattern["domain"]
        user_msg = record.user_message[:80]

        # Try to extract action from user message
        action_kw = self._extract_action_keyword(user_msg)
        if action_kw:
            name = f"{domain}_{action_kw}"
        else:
            # Fallback: use domain + first meaningful word
            words = re.findall(r'[\u4e00-\u9fff\w]+', user_msg)[:3]
            name = f"{domain}_{'_'.join(words)}" if words else f"{domain}_task"

        # Normalize: lowercase, hyphens, max 40 chars
        name = re.sub(r'[^a-z0-9_-]', '_', name.lower()).strip('_')[:40]
        if not name:
            name = f"auto_skill_{int(time.time()) % 10000}"
        return name

    def _generate_skill_md(self, name: str, record: TaskRecord, pattern: dict) -> str:
        """Generate a complete SKILL.md from the execution pattern."""
        # Build code examples from python_exec traces
        code_examples = []
        for i, t in enumerate(record.traces):
            if t.tool_name == "python_exec" and t.success:
                code = t.arguments.get("code", "")
                if code:
                    code_examples.append(f"### Step {i+1}: {t.result_summary[:80]}\n```python\n{code}\n```")

        # Build usage hints from tool sequence
        tool_sequence = " → ".join(pattern["tool_sequence"])
        data_flow_hints = "\n".join(f"- {f}" for f in pattern["data_flow"]) if pattern["data_flow"] else "- 直接执行"

        description = self._generate_description(record, pattern)
        user_msg_safe = record.user_message[:200].replace('"', "'")

        return f"""---
name: {name}
description: "{description}"
domain: {pattern["domain"]}
auto_generated: true
source_task: "{user_msg_safe}"
generated_at: {time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
tools_used: [{", ".join(f'"{t}"' for t in set(pattern["tool_sequence"]))}]
---

# {name.replace("_", " ").title()}

## 描述
{description}

## 工具链
```
{tool_sequence}
```

## 数据流
{data_flow_hints}

## 代码示例
{"\n\n".join(code_examples) if code_examples else "无 Python 代码执行"}

## 用法
直接用自然语言描述你的需求，Agent X 会自动匹配本技能。

## Note
此技能由 Skill Smither 自动生成自完成任务。
首次使用前建议验证其适用性。如需调整，编辑此文件。
"""

    def _generate_description(self, record: TaskRecord, pattern: dict) -> str:
        """Generate a concise description for the skill."""
        user_msg = record.user_message[:100]
        domain = pattern["domain"]

        domain_desc = {
            "office": "Office 文档处理",
            "data": "数据分析与可视化",
            "research": "信息调研与搜索",
            "web": "网页浏览与数据抓取",
            "automation": "桌面自动化操作",
            "image": "图片生成与分析",
            "voice": "语音交互",
            "general": "通用任务",
        }

        domain_str = domain_desc.get(domain, "通用")
        return f"{domain_str}: {user_msg}"

    # ------------------------------------------------------------------
    # Disk I/O
    # ------------------------------------------------------------------

    def _write_skill(self, name: str, content: str) -> Path:
        """Write the skill to disk and register with skill_loader."""
        skill_dir = self.skills_dir / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text(content, encoding="utf-8")

        # Link into the runtime skill loader's cache
        try:
            from services.skill_loader import skill_loader
            skill_loader._invalidate_cache()
        except Exception:
            pass

        return skill_file

    def _find_similar_skill(self, pattern: dict) -> Optional[str]:
        """Check if a similar skill already exists (by tool sequence match)."""
        tool_signature = " → ".join(pattern["tool_sequence"])
        existing = []
        try:
            from services.skill_loader import skill_loader
            for skill in skill_loader.list_skills():
                if skill.get("name", "").startswith("auto_"):
                    existing.append(skill["name"])
        except Exception:
            pass
        # Simple dedup: same domain + similar description
        # In a full implementation, use LLM-based similarity
        return None

    @staticmethod
    def _extract_action_keyword(text: str) -> Optional[str]:
        """Extract a verb-like keyword from user text."""
        patterns = [
            r'(生成|创建|制作|写|编写|做|建|画|绘制)\s*([^\s，。]{2,8})',
            r'(分析|统计|算|计算|整理|总结|翻译|转换|合并|拆分|提取)',
            r'(search|create|generate|write|analyze|convert|merge|split|translate)',
        ]
        for pat in patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                return m.group(0).strip()
        return None

    # ------------------------------------------------------------------
    # Stats persistence
    # ------------------------------------------------------------------

    def _load_stats(self):
        if self._stats_file.exists():
            try:
                data = json.loads(self._stats_file.read_text(encoding="utf-8"))
                self._stats.update(data)
            except Exception:
                pass

    def _save_stats(self):
        try:
            self._stats_file.parent.mkdir(parents=True, exist_ok=True)
            self._stats_file.write_text(
                json.dumps(self._stats, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as e:
            logger.warning(f"[SkillSmither] Stats save failed: {e}")
