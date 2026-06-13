"""
Agent X - Cron 定时任务调度器
支持 Cron 表达式和一次性定时任务
"""
import asyncio
import json
import os
import re
import time
from datetime import datetime, timedelta
from typing import Any, Callable
from logger import logger

# 简易 Cron 解析器（5 字段: 分 时 日 月 周）
CRON_FIELDS = ['minute', 'hour', 'day', 'month', 'dow']
CRON_SPECIAL = {'*': 'any', '/': 'step', ',': 'list', '-': 'range'}


def _parse_field(field: str, min_val: int, max_val: int) -> set[int]:
    """解析单个 cron 字段为允许值的集合"""
    allowed = set()
    for part in field.split(','):
        if '/' in part:
            base, step = part.split('/', 1)
            start = min_val if base == '*' else int(base)
            step = int(step)
            for v in range(start, max_val + 1, step):
                allowed.add(v)
        elif '-' in part:
            start, end = map(int, part.split('-', 1))
            for v in range(start, end + 1):
                allowed.add(v)
        elif part == '*':
            allowed = set(range(min_val, max_val + 1))
        else:
            allowed.add(int(part))
    return allowed


def _matches_cron(cron_expr: str, now: datetime) -> bool:
    """检查当前时间是否匹配 cron 表达式"""
    fields = cron_expr.strip().split()
    if len(fields) != 5:
        return False

    ranges = [
        (0, 59),   # minute
        (0, 23),   # hour
        (1, 31),   # day
        (1, 12),   # month
        (0, 6),    # dow (0=Sun)
    ]

    values = [now.minute, now.hour, now.day, now.month, now.weekday()]
    for i, (field, (lo, hi)) in enumerate(zip(fields, ranges)):
        allowed = _parse_field(field, lo, hi)
        if values[i] not in allowed:
            return False
    return True


class CronJob:
    def __init__(self, job_id: str, schedule: str, prompt: str, enabled: bool = True):
        self.job_id = job_id
        self.schedule = schedule
        self.prompt = prompt
        self.enabled = enabled
        self.last_run: float | None = None
        self.next_run: float | None = None
        self.created_at = time.time()

    def should_run(self, now: datetime) -> bool:
        if not self.enabled:
            return False
        if self.last_run and (time.time() - self.last_run) < 60:
            return False
        return _matches_cron(self.schedule, now)


class OneTimeJob:
    def __init__(self, job_id: str, run_at: str, prompt: str):
        self.job_id = job_id
        self.run_at = run_at
        self.prompt = prompt
        self.executed = False

    def should_run(self, now: datetime) -> bool:
        if self.executed:
            return False
        try:
            target = datetime.fromisoformat(self.run_at.replace('/', '-'))
            return now >= target
        except ValueError:
            return False


class CronScheduler:
    def __init__(self):
        self.cron_jobs: dict[str, CronJob] = {}
        self.onetime_jobs: dict[str, OneTimeJob] = {}
        self._running = False
        self._callback: Callable | None = None
        self._tasks_file: str | None = None

    def set_callback(self, callback: Callable[[str, str], Any]):
        """设置任务执行回调 (prompt, job_id) -> None"""
        self._callback = callback

    def load_from_file(self, filepath: str):
        """从 JSON 文件加载任务列表"""
        self._tasks_file = filepath
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                try:
                    data = json.load(f)
                except (json.JSONDecodeError, ValueError):
                    data = {}
                    logger.warning("cron_tasks.json is empty or malformed, starting fresh")
            for job in data.get('cron', []):
                cj = CronJob(job['id'], job['schedule'], job['prompt'], job.get('enabled', True))
                self.cron_jobs[job['id']] = cj
            for job in data.get('onetime', []):
                oj = OneTimeJob(job['id'], job['run_at'], job['prompt'])
                self.onetime_jobs[job['id']] = oj

    def save_to_file(self):
        """保存任务列表到 JSON 文件"""
        if not self._tasks_file:
            return
        data = {
            'cron': [
                {'id': j.job_id, 'schedule': j.schedule, 'prompt': j.prompt, 'enabled': j.enabled}
                for j in self.cron_jobs.values()
            ],
            'onetime': [
                {'id': j.job_id, 'run_at': j.run_at, 'prompt': j.prompt}
                for j in self.onetime_jobs.values() if not j.executed
            ],
        }
        os.makedirs(os.path.dirname(self._tasks_file) or '.', exist_ok=True)
        with open(self._tasks_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def add_cron(self, job_id: str, schedule: str, prompt: str) -> CronJob:
        job = CronJob(job_id, schedule, prompt)
        self.cron_jobs[job_id] = job
        self.save_to_file()
        return job

    def add_onetime(self, job_id: str, run_at: str, prompt: str) -> OneTimeJob:
        job = OneTimeJob(job_id, run_at, prompt)
        self.onetime_jobs[job_id] = job
        self.save_to_file()
        return job

    def remove(self, job_id: str):
        self.cron_jobs.pop(job_id, None)
        self.onetime_jobs.pop(job_id, None)
        self.save_to_file()

    def disable(self, job_id: str) -> bool:
        """禁用任务"""
        if job_id in self.cron_jobs:
            self.cron_jobs[job_id].enabled = False
            self.save_to_file()
            return True
        return False

    def enable(self, job_id: str) -> bool:
        """启用任务"""
        if job_id in self.cron_jobs:
            self.cron_jobs[job_id].enabled = True
            self.save_to_file()
            return True
        return False

    def update(self, job_id: str, schedule: str = None, prompt: str = None, enabled: bool = None) -> bool:
        """更新任务属性"""
        if job_id in self.cron_jobs:
            job = self.cron_jobs[job_id]
            if schedule is not None:
                job.schedule = schedule
            if prompt is not None:
                job.prompt = prompt
            if enabled is not None:
                job.enabled = enabled
            self.save_to_file()
            return True
        return False

    def list_jobs(self) -> list[dict]:
        result = []
        for j in self.cron_jobs.values():
            result.append({
                'id': j.job_id, 'type': 'cron', 'schedule': j.schedule,
                'prompt': j.prompt, 'enabled': j.enabled,
            })
        for j in self.onetime_jobs.values():
            if not j.executed:
                result.append({
                    'id': j.job_id, 'type': 'onetime', 'run_at': j.run_at,
                    'prompt': j.prompt,
                })
        return result

    async def tick(self):
        """检查并触发到期的任务"""
        now = datetime.now()
        for job in list(self.cron_jobs.values()):
            if job.should_run(now) and self._callback:
                job.last_run = time.time()
                try:
                    await self._callback(job.prompt, job.job_id)
                except Exception as e:
                    logger.info(f'[Cron] Job {job.job_id} error: {e}')

        for job in list(self.onetime_jobs.values()):
            if job.should_run(now) and self._callback:
                job.executed = True
                try:
                    await self._callback(job.prompt, job.job_id)
                except Exception as e:
                    logger.info(f'[Cron] OneTime {job.job_id} error: {e}')
        self.save_to_file()

    async def run(self, interval: int = 30):
        """主循环，每 interval 秒检查一次"""
        self._running = True
        while self._running:
            await self.tick()
            await asyncio.sleep(interval)

    def stop(self):
        self._running = False


# 全局实例
cron_scheduler = CronScheduler()