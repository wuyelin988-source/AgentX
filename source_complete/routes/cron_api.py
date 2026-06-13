"""定时任务 API 路由"""
from fastapi import APIRouter, HTTPException
import time, json
from services.cron_scheduler import cron_scheduler
from config import AGENT_DIR
from schemas import CronJobCreate, CronJobUpdate

router = APIRouter(prefix="/api/cron", tags=["cron"])

@router.get("")
async def list_cron_jobs():
    return {"jobs": cron_scheduler.list_jobs()}

@router.post("")
async def create_cron_job(body: CronJobCreate):
    job_id = body.id or f"cron_{int(time.time())}"
    if body.type == "onetime":
        if not body.run_at:
            raise HTTPException(status_code=400, detail="一次性任务需要提供 run_at 时间")
        job = cron_scheduler.add_onetime(job_id, body.run_at, body.prompt)
    else:
        if len(body.schedule.split()) != 5:
            raise HTTPException(status_code=400, detail="Cron 表达式必须是 5 段：分 时 日 月 周")
        job = cron_scheduler.add_cron(job_id, body.schedule, body.prompt)
    return {"status": "ok", "job": {"id": job.job_id}}

@router.delete("/{job_id}")
async def delete_cron_job(job_id: str):
    cron_scheduler.remove(job_id)
    return {"status": "ok"}

@router.put("/{job_id}")
async def update_cron_job(job_id: str, body: CronJobUpdate):
    job = cron_scheduler.cron_jobs.get(job_id) or cron_scheduler.onetime_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="定时任务不存在")
    updates = body.model_dump(exclude_unset=True)
    if "prompt" in updates:
        if not updates["prompt"]:
            raise HTTPException(status_code=400, detail="定时任务内容不能为空")
        job.prompt = updates["prompt"]
    if job_id in cron_scheduler.cron_jobs:
        if "schedule" in updates:
            if len(updates["schedule"].split()) != 5:
                raise HTTPException(status_code=400, detail="Cron 表达式必须是 5 段：分 时 日 月 周")
            job.schedule = updates["schedule"]
        if "enabled" in updates:
            job.enabled = bool(updates["enabled"])
    elif "run_at" in updates:
        if not updates["run_at"]:
            raise HTTPException(status_code=400, detail="一次性任务需要提供 run_at 时间")
        job.run_at = updates["run_at"]
    cron_scheduler.save_to_file()
    return {"status": "ok", "job": {"id": job_id}}

@router.get("/{job_id}/logs")
async def get_cron_logs(job_id: str):
    log_path = AGENT_DIR / "cron_logs" / f"{job_id}.json"
    if not log_path.exists():
        return {"job_id": job_id, "logs": None, "message": "暂无执行日志"}
    try:
        return {"job_id": job_id, "logs": json.loads(log_path.read_text(encoding="utf-8"))}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"读取日志失败：{exc}")
