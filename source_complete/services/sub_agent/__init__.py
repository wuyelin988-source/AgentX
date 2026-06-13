"""
Sub-Agent Engine v1.0 — Parallel, isolated sub-agents for multi-workstream tasks.
Hermes-level: spawn sub-agents with their own conversations, sandboxes, and outputs.

Key design:
1. SubAgent — lightweight container with isolated context + tool registry
2. SubAgentPool — manages lifecycle, concurrency, result collection
3. Integration with Sandbox for safe code execution
4. Task splitting: main agent → decompose → sub-agent parallel execution → merge results
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from logger import logger

import config


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class SubAgentConfig:
    """Configuration for a single sub-agent."""
    name: str
    task: str
    work_dir: str = ""
    tools: list[str] = field(default_factory=lambda: ["python_exec", "read_file", "write_file", "search_web"])
    timeout: int = 120
    model_config: Optional[dict] = None
    parent_task_id: str = ""

    def __post_init__(self):
        if not self.work_dir:
            self.work_dir = str(config.WORKSPACE_DIR / f"_subagent_{uuid.uuid4().hex[:8]}")


@dataclass
class SubAgentResult:
    """Result from a single sub-agent execution."""
    name: str
    task: str
    status: str  # "completed" | "failed" | "timeout"
    output: str
    artifacts: list[dict] = field(default_factory=list)
    error: Optional[str] = None
    elapsed_ms: int = 0
    work_dir: str = ""


# ---------------------------------------------------------------------------
# Sub-Agent implementation
# ---------------------------------------------------------------------------

class SubAgent:
    """
    An isolated sub-agent that runs its own task with its own context.
    
    Unlike the main AgentLoop, SubAgent does NOT talk to a remote LLM.
    It executes deterministic tool sequences defined by the main agent's split.
    For LLM-powered sub-agents, it calls the same model_router but with a 
    stripped-down system prompt focused on its specific sub-task.
    """

    def __init__(self, config: SubAgentConfig):
        self.config = config
        self.result = SubAgentResult(
            name=config.name,
            task=config.task,
            status="running",
        )
        self._work_dir = Path(config.work_dir)
        self._work_dir.mkdir(parents=True, exist_ok=True)

    async def run(self) -> SubAgentResult:
        """Execute the sub-agent's task and return results."""
        start_time = time.time()
        try:
            result = await asyncio.wait_for(
                self._execute(),
                timeout=self.config.timeout,
            )
            elapsed = int((time.time() - start_time) * 1000)

            self.result.status = "completed"
            self.result.output = result.get("output", "")
            self.result.artifacts = self._collect_artifacts()
            self.result.elapsed_ms = elapsed
            self.result.work_dir = str(self._work_dir)

        except asyncio.TimeoutError:
            self.result.status = "timeout"
            self.result.error = f"Timeout after {self.config.timeout}s"
            self.result.elapsed_ms = self.config.timeout * 1000

        except Exception as e:
            self.result.status = "failed"
            self.result.error = str(e)
            self.result.elapsed_ms = int((time.time() - start_time) * 1000)

        return self.result

    async def _execute(self) -> dict:
        """Execute the sub-task in the sub-agent's isolated environment."""
        task = self.config.task
        tools = self.config.tools

        # Determine execution strategy based on task content and available tools
        if "python_exec" in tools and self._is_code_task(task):
            return await self._execute_code(task)

        if "search_web" in tools and self._is_search_task(task):
            return await self._execute_search(task)

        # Default: execute as a script
        return await self._execute_script(task)

    def _is_code_task(self, task: str) -> bool:
        """Check if the task involves code execution."""
        indicators = [
            "python", "code", "script", "计算", "数据处理", "分析",
            "pandas", "numpy", "matplotlib", "plt", "pd.",
            "def ", "import ", "print(", "for ", "while ",
        ]
        return any(ind in task.lower() for ind in indicators)

    def _is_search_task(self, task: str) -> bool:
        """Check if the task requires web search."""
        indicators = [
            "搜索", "查询", "查", "search", "find", "lookup",
            "get information", "retrieve", "fetch",
            "最新", "今天", "新闻", "news",
        ]
        return any(ind in task.lower() for ind in indicators)

    async def _execute_code(self, task: str) -> dict:
        """Execute Python code via sandbox."""
        try:
            from services.sandbox import execute_code
            result = execute_code(
                code=task,
                work_dir=str(self._work_dir),
                task_id=self.config.parent_task_id,
            )
            if isinstance(result, dict):
                return result
            return {"output": str(result)}
        except ImportError:
            # Fallback: direct execution
            import subprocess
            import sys
            proc = subprocess.run(
                [sys.executable, "-c", task],
                capture_output=True, text=True, timeout=30,
                cwd=str(self._work_dir),
            )
            return {
                "output": proc.stdout.strip() or proc.stderr.strip() or "(no output)",
                "returncode": proc.returncode,
            }
        except Exception as e:
            return {"error": str(e), "output": ""}

    async def _execute_search(self, task: str) -> dict:
        """Execute web search."""
        try:
            from services.web_search import search_web
            # Extract query from task
            query = self._extract_query(task)
            result = await search_web(query or task, max_results=10)
            return result
        except Exception as e:
            return {"error": str(e), "output": ""}

    async def _execute_script(self, task: str) -> dict:
        """Execute a generic script (fallback)."""
        # Write the task instructions to a file in work_dir, then return
        task_file = self._work_dir / "TASK.md"
        task_file.write_text(
            f"# Sub-Agent Task: {self.config.name}\n\n{task}\n\n"
            f"Started at: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Timeout: {self.config.timeout}s\n"
            f"Tools available: {', '.join(self.config.tools)}\n",
            encoding="utf-8",
        )
        return {"output": f"Task written to {task_file}", "artifacts": [str(task_file)]}

    def _extract_query(self, text: str) -> Optional[str]:
        """Extract search query from task text."""
        # Remove instruction prefixes
        for prefix in ["搜索", "查一下", "查询", "搜", "search for", "find", "look up"]:
            if text.lower().startswith(prefix):
                return text[len(prefix):].strip()
        return text.strip()[:200]

    def _collect_artifacts(self) -> list[dict]:
        """Collect files generated in the work directory."""
        artifacts = []
        if not self._work_dir.exists():
            return artifacts
        for f in sorted(self._work_dir.iterdir()):
            if f.is_file() and not f.name.startswith("."):
                artifacts.append({
                    "name": f.name,
                    "path": str(f),
                    "size": f.stat().st_size,
                    "source": self.config.name,
                })
        return artifacts


# ---------------------------------------------------------------------------
# Sub-Agent Pool (concurrency manager)
# ---------------------------------------------------------------------------

class SubAgentPool:
    """
    Manages a pool of sub-agents running in parallel.
    
    Usage:
        pool = SubAgentPool(max_concurrent=3)
        sub1 = SubAgentConfig(name="web_search_1", task="搜索 python async", tools=["search_web"])
        sub2 = SubAgentConfig(name="data_analysis", task="import pandas...", tools=["python_exec"])
        results = await pool.run_all([sub1, sub2])
    """

    def __init__(self, max_concurrent: int = 3):
        self.max_concurrent = max_concurrent
        self._running: dict[str, asyncio.Task] = {}

    async def run_all(self, configs: list[SubAgentConfig]) -> list[SubAgentResult]:
        """Run multiple sub-agents in parallel with concurrency limit."""
        semaphore = asyncio.Semaphore(self.max_concurrent)

        async def _run_one(cfg: SubAgentConfig) -> SubAgentResult:
            async with semaphore:
                agent = SubAgent(cfg)
                return await agent.run()

        tasks = [_run_one(cfg) for cfg in configs]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        final_results = []
        for r in results:
            if isinstance(r, SubAgentResult):
                final_results.append(r)
            elif isinstance(r, Exception):
                final_results.append(SubAgentResult(
                    name="unknown",
                    task="",
                    status="failed",
                    output="",
                    error=str(r),
                ))
            else:
                final_results.append(SubAgentResult(
                    name="unknown",
                    task="",
                    status="failed",
                    output="",
                    error=str(r),
                ))

        return final_results

    async def run_one(self, config: SubAgentConfig) -> SubAgentResult:
        """Run a single sub-agent."""
        results = await self.run_all([config])
        return results[0] if results else SubAgentResult(
            name=config.name, task=config.task,
            status="failed", output="",
            error="No result returned",
        )


# ---------------------------------------------------------------------------
# Task Decomposer (analyzes a complex task and splits into sub-tasks)
# ---------------------------------------------------------------------------

class TaskDecomposer:
    """
    Analyzes a complex user task and proposes optimal sub-task breakdown.
    Used by the main agent before delegating to sub-agents.
    """

    @staticmethod
    def decompose(task: str) -> list[SubAgentConfig]:
        """
        Decompose a complex task into sub-tasks.
        Returns a list of SubAgentConfig that can be run in parallel.
        
        Current decomposition patterns:
        - Research + Report: split search then compile
        - Data fetch + Chart: split data collection then visualization
        - Multi-source info gathering: split by source
        """
        task_lower = task.lower()

        sub_tasks = []

        # Pattern 1: Multi-topic research
        topics = TaskDecomposer._extract_topics(task)
        if len(topics) >= 2:
            for topic in topics:
                sub_tasks.append(SubAgentConfig(
                    name=f"research_{topic[:20]}",
                    task=f"搜索关于「{topic}」的信息，返回关键事实和数据",
                    tools=["search_web"],
                    timeout=60,
                ))
            return sub_tasks

        # Pattern 2: Data + Chart
        if any(kw in task_lower for kw in ["图表", "chart", "plot", "可视化", "visualize"]):
            has_data = any(kw in task_lower for kw in ["数据", "data", "csv", "统计", "分析"])
            if has_data:
                sub_tasks.append(SubAgentConfig(
                    name="data_analysis",
                    task=f"分析以下数据: {task}",
                    tools=["python_exec", "read_file", "write_file"],
                    timeout=90,
                ))
                return sub_tasks

        # Pattern 3: Multi-website gathering
        websites = TaskDecomposer._extract_urls(task)
        if len(websites) >= 2:
            for url in websites:
                sub_tasks.append(SubAgentConfig(
                    name=f"fetch_{url.split('/')[-1][:20]}",
                    task=f"访问 {url} 并提取关键信息",
                    tools=["browser_navigate", "read_file"],
                    timeout=60,
                ))
            return sub_tasks

        # Default: single sub-task
        sub_tasks.append(SubAgentConfig(
            name="main_task",
            task=task,
            timeout=120,
        ))
        return sub_tasks

    @staticmethod
    def _extract_topics(text: str) -> list[str]:
        """Extract multiple topics from task (heuristic)."""
        # Look for list markers or "和" / "与" / "以及"
        parts = re.split(r'[和、与以及,，;；\n]+', text)
        parts = [p.strip() for p in parts if len(p.strip()) > 5]
        return parts[:5]  # max 5 topics

    @staticmethod
    def _extract_urls(text: str) -> list[str]:
        """Extract URLs from text."""
        return re.findall(r'https?://[^\s,，。<>"]+', text)


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

_sub_agent_pool: Optional[SubAgentPool] = None

def get_sub_agent_pool() -> SubAgentPool:
    global _sub_agent_pool
    if _sub_agent_pool is None:
        _sub_agent_pool = SubAgentPool()
    return _sub_agent_pool
