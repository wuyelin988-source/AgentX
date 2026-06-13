"""
Learning Loop v1.0 — Self-improvement engine. 
Hermes-level: records failure patterns, success strategies, and self-corrects.

Key design:
1. Logs every task outcome (success/failure, pattern, error signature)
2. Detects recurring failure patterns → suggest skill/approach change
3. Maintains a strategy memory: "when X fails, try Y instead"
4. Feeds back into AgentLoop system prompt as learned_strategies
"""

from __future__ import annotations

import json
import hashlib
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from logger import logger

import config


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class StrategyRecord:
    """A learned strategy — "pattern → approach" mapping."""
    id: str
    failure_pattern: str          # e.g. "ModuleNotFoundError: pandas"
    failure_type: str             # import / syntax / permission / timeout / etc
    suggested_approach: str       # e.g. "pip install pandas"
    success_count: int = 0
    fail_count: int = 0
    last_seen: float = 0.0
    first_seen: float = 0.0
    confidence: float = 0.0       # 0.0 → 1.0

@dataclass
class TaskOutcome:
    """Record of a single task execution outcome."""
    task_id: str
    task_type: str                # craft / research / plan / ask
    success: bool
    error_type: Optional[str]     # import / syntax / timeout / tool_failure / etc
    error_signature: Optional[str]
    tool_sequence: list[str]
    iteration_count: int
    elapsed_ms: int
    timestamp: float = field(default_factory=time.time)


# ---------------------------------------------------------------------------
# Learning Loop Engine
# ---------------------------------------------------------------------------

class LearningLoop:
    """
    Continuously learns from task outcomes and improves strategies.

    Flow:
    1. record_outcome(task_outcome) — called after every task
    2. _classify_error() — classify the error type
    3. _update_strategies() — update or create strategy records
    4. _detect_recurring() — detect patterns that recur > 3 times
    5. get_learned_strategies() — returns distilled strategies for system prompt
    6. get_improvement_suggestions() — actionable suggestions based on data
    """

    def __init__(self):
        self._outcomes: list[TaskOutcome] = []
        self._strategies: dict[str, StrategyRecord] = {}  # key = failure_signature
        self._stats: dict = {
            "total_tasks": 0,
            "successes": 0,
            "failures": 0,
            "strategies_learned": 0,
            "recurring_patterns_detected": 0,
        }
        self._data_dir = config.AGENT_DIR / "data" / "learning_loop"
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._load()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def record_outcome(self, outcome: TaskOutcome):
        """Record a task outcome and learn from it."""
        self._outcomes.append(outcome)
        self._stats["total_tasks"] += 1

        if outcome.success:
            self._stats["successes"] += 1
        else:
            self._stats["failures"] += 1
            if outcome.error_type and outcome.error_signature:
                self._learn_from_failure(outcome)

        # Periodically detect recurring patterns
        if len(self._outcomes) % 10 == 0:
            self._detect_recurring_patterns()

        # Persist every 5 outcomes
        if len(self._outcomes) % 5 == 0:
            self._save()

    def get_learned_strategies(self) -> str:
        """
        Return a formatted string of learned strategies for injection 
        into the AgentLoop system prompt.
        
        This is the key output — fed into every new conversation.
        """
        if not self._strategies:
            return ""

        high_confidence = [
            s for s in self._strategies.values()
            if s.confidence >= 0.3
        ]

        if not high_confidence:
            return ""

        lines = [
            "## Learned Strategies (from past experience)",
            "",
        ]
        for s in sorted(high_confidence, key=lambda x: x.confidence, reverse=True)[:5]:
            lines.append(f"- {s.failure_pattern} → {s.suggested_approach}")
            lines.append(f"  (confidence: {s.confidence:.0%}, success: {s.success_count}, fail: {s.fail_count})")

        lines.append("")
        return "\n".join(lines)

    def get_improvement_suggestions(self) -> list[dict]:
        """Get actionable improvement suggestions based on learning data."""
        suggestions = []

        # 1. Suggest skills for recurring patterns
        recurring = [
            s for s in self._strategies.values()
            if s.fail_count >= 3 and s.confidence < 0.3
        ]
        for s in recurring:
            suggestions.append({
                "type": "skill_creation",
                "priority": "high" if s.fail_count >= 5 else "medium",
                "pattern": s.failure_pattern,
                "suggestion": f"Create a specific skill for {s.failure_pattern} — recurring failure {s.fail_count} times",
                "approach": s.suggested_approach,
            })

        # 2. Suggest toolkit additions
        import_errors = [
            o for o in self._outcomes
            if not o.success and o.error_type == "import"
        ]
        if len(import_errors) >= 3:
            missing_packages = set()
            for o in import_errors:
                if o.error_signature:
                    missing_packages.add(o.error_signature.split(":")[0] if ":" in o.error_signature else o.error_signature)
            if missing_packages:
                suggestions.append({
                    "type": "package_add",
                    "priority": "medium",
                    "pattern": "missing imports",
                    "suggestion": f"Consider adding these packages: {', '.join(missing_packages)}",
                })

        # 3. Suggest timeout adjustments
        timeouts = [o for o in self._outcomes if not o.success and o.error_type == "timeout"]
        if len(timeouts) >= 3:
            suggestions.append({
                "type": "config_change",
                "priority": "low",
                "pattern": "timeout",
                "suggestion": "Multiple timeouts detected — consider increasing max_iterations or tool timeouts",
            })

        return suggestions

    def get_stats(self) -> dict:
        return dict(self._stats)

    # ------------------------------------------------------------------
    # Failure learning
    # ------------------------------------------------------------------

    def _learn_from_failure(self, outcome: TaskOutcome):
        """Learn from a failure — update or create strategy."""
        sig = outcome.error_signature or "unknown"
        failure_type = outcome.error_type or "unknown"

        # Classify error
        strategy = self._classify_strategy(failure_type, sig, outcome)

        # Find or create strategy record
        key = hashlib.md5(f"{failure_type}:{sig[:50]}".encode()).hexdigest()[:16]
        now = time.time()

        if key in self._strategies:
            record = self._strategies[key]
            record.fail_count += 1
            record.last_seen = now
            if strategy:
                record.suggested_approach = strategy
        else:
            record = StrategyRecord(
                id=key,
                failure_pattern=sig[:100],
                failure_type=failure_type,
                suggested_approach=strategy or "尝试更换方法或工具",
                first_seen=now,
                last_seen=now,
                fail_count=1,
            )
            self._strategies[key] = record
            self._stats["strategies_learned"] += 1

        # Update confidence: base of 0.3 for recorded failures, +0.1 per success
        total = record.success_count + record.fail_count
        if total > 0:
            base_conf = 0.3  # base confidence that a learned pattern exists
            record.confidence = min(base_conf + (record.success_count / total) * 0.7, 1.0)
        else:
            record.confidence = 0.6

    def _classify_error(self, outcome: TaskOutcome) -> Optional[str]:
        """Classify the error type from outcome data."""
        sig = (outcome.error_signature or "").lower()

        if "importerror" in sig or "modulenotfound" in sig:
            return "import"
        if "timeout" in sig or "timed out" in sig:
            return "timeout"
        if "syntaxerror" in sig or "indentation" in sig:
            return "syntax"
        if "permission" in sig or "access denied" in sig or "denied" in sig:
            return "permission"
        if "filenotfound" in sig or "no such file" in sig:
            return "file_not_found"
        if "connection" in sig or "refused" in sig or "network" in sig:
            return "network"
        if "memory" in sig or "out of memory" in sig:
            return "memory"
        if "keyerror" in sig or "attributeerror" in sig:
            return "data_error"
        if any(t in outcome.tool_sequence for t in ["search_web", "browser_navigate"]) and not outcome.success:
            return "tool_failure"

        return "unknown"

    def _classify_strategy(self, error_type: str, sig: str, outcome: TaskOutcome) -> str:
        """Determine the suggested strategy for this error type."""
        sig_lower = sig.lower()
        strategies = {
            "import": self._resolve_import_strategy(sig_lower),
            "timeout": "简化任务或增加超时时间。将大任务拆分为多个小步骤执行。",
            "syntax": "修正语法错误。在写入代码前先检查语法：`python -c \"compile(open('path').read(), 'test', 'exec')\"`",
            "permission": "改用低权限操作。如需管理员权限，提示用户手动执行。",
            "file_not_found": "先检查文件是否存在（list_files / os.path.exists），再读取。",
            "network": "检查 URL 是否正确。如果是被墙网站，使用国内替代源。",
            "memory": "减少数据量：分页加载/采样/降低精度。使用生成器而非列表。",
            "data_error": "先检查数据结构和键名（print keys / head / summary），再访问字段。",
            "tool_failure": "更换工具或方法。搜索失败就换浏览器，浏览器失败就换API。",
        }
        return strategies.get(error_type, "上次方法失败，换一种方式重试。")

    def _resolve_import_strategy(self, sig: str) -> str:
        """Resolve import errors with specific package suggestions."""
        common_missing = {
            "pandas": "pip install pandas",
            "numpy": "pip install numpy",
            "matplotlib": "pip install matplotlib",
            "requests": "pip install requests",
            "beautifulsoup": "pip install beautifulsoup4",
            "openpyxl": "pip install openpyxl",
            "python-docx": "pip install python-docx",
            "python-pptx": "pip install python-pptx",
            "pypdf": "pip install pypdf",
            "pdfplumber": "pip install pdfplumber",
            "pymupdf": "pip install pymupdf",
            "reportlab": "pip install reportlab",
            "pillow": "pip install Pillow",
            "selenium": "pip install selenium",
            "playwright": "pip install playwright",
            "yfinance": "pip install yfinance",
            "akshare": "pip install akshare",
            "duckduckgo_search": "pip install duckduckgo-search",
            "httpx": "pip install httpx",
            "aiohttp": "pip install aiohttp",
            "jinja2": "pip install jinja2",
            "markdown": "pip install markdown",
        }

        for pkg, cmd in common_missing.items():
            if pkg in sig:
                return f"缺少 {pkg} 包。使用 `pip_install` 工具安装：{cmd}"

        # Try to extract package name from error
        m = re.search(r"no module named ['\"]?(\w+)", sig, re.IGNORECASE)
        if m:
            pkg = m.group(1)
            return f"缺少 {pkg} 包。先使用 pip_install 安装 `{pkg}`，然后重试。"

        return "缺少 Python 依赖包。先使用 pip_install 安装缺失包，再重试。"

    # ------------------------------------------------------------------
    # Pattern detection
    # ------------------------------------------------------------------

    def _detect_recurring_patterns(self):
        """Detect patterns that recur too often."""
        # Group by error_signature
        sig_counts = defaultdict(int)
        for o in self._outcomes:
            if not o.success and o.error_signature:
                sig_counts[o.error_signature] += 1

        for sig, count in sig_counts.items():
            if count >= 3 and sig not in [s.failure_pattern for s in self._strategies.values()]:
                self._stats["recurring_patterns_detected"] += 1
                logger.info(f"[LearningLoop] Recurring failure pattern: {sig} ({count}x)")

    # ------------------------------------------------------------------
    # Record success feedback
    # ------------------------------------------------------------------

    def record_success_strategy(self, failure_pattern: str, approach: str):
        """
        When a learned strategy is used and succeeds, record the positive feedback.
        This increases the strategy's confidence score.
        """
        for record in self._strategies.values():
            if record.failure_pattern == failure_pattern:
                record.success_count += 1
                total = record.success_count + record.fail_count
                if total > 0:
                    base_conf = 0.3
                    record.confidence = min(base_conf + (record.success_count / total) * 0.7, 1.0)
                else:
                    record.confidence = 0.5
                record.last_seen = time.time()
                self._save()
                return

        # New positive strategy
        key = hashlib.md5(failure_pattern.encode()).hexdigest()[:16]
        self._strategies[key] = StrategyRecord(
            id=key,
            failure_pattern=failure_pattern,
            failure_type="user_correction",
            suggested_approach=approach,
            success_count=1,
            first_seen=time.time(),
            last_seen=time.time(),
            confidence=0.5,
        )
        self._save()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self):
        outcomes_file = self._data_dir / "outcomes.json"
        strategies_file = self._data_dir / "strategies.json"
        stats_file = self._data_dir / "stats.json"

        if outcomes_file.exists():
            try:
                data = json.loads(outcomes_file.read_text(encoding="utf-8"))
                self._outcomes = [TaskOutcome(**o) for o in data]
            except Exception as e:
                logger.warning(f"[LearningLoop] Failed to load outcomes: {e}")

        if strategies_file.exists():
            try:
                data = json.loads(strategies_file.read_text(encoding="utf-8"))
                self._strategies = {k: StrategyRecord(**v) for k, v in data.items()}
            except Exception as e:
                logger.warning(f"[LearningLoop] Failed to load strategies: {e}")

        if stats_file.exists():
            try:
                self._stats.update(json.loads(stats_file.read_text(encoding="utf-8")))
            except Exception:
                pass

    def _save(self):
        outcomes_file = self._data_dir / "outcomes.json"
        strategies_file = self._data_dir / "strategies.json"
        stats_file = self._data_dir / "stats.json"

        try:
            outcomes_file.write_text(
                json.dumps([o.__dict__ for o in self._outcomes[-100:]], ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            strategies_file.write_text(
                json.dumps({k: v.__dict__ for k, v in self._strategies.items()}, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            stats_file.write_text(
                json.dumps(self._stats, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as e:
            logger.warning(f"[LearningLoop] Save failed: {e}")


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

_learning_loop: Optional[LearningLoop] = None

def get_learning_loop() -> LearningLoop:
    global _learning_loop
    if _learning_loop is None:
        _learning_loop = LearningLoop()
    return _learning_loop
