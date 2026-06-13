"""
Agent X - WPS 协作服务
支持 IM 聊天、邮箱、日程、会议
"""
import os
import json
from logger import logger

# WPS协作 API base (通过 WPS 开放平台)
WOA_API_BASE = "https://wpassist.wxwork.qq.com"

async def send_im_message(to_user: str, content: str, msg_type: str = "text") -> dict:
    """发送 IM 消息"""
    token = os.getenv("WPS_WOA_TOKEN") or os.getenv("WOA_ACCESS_TOKEN")
    if not token:
        return {"error": "未配置 WPS_WOA_TOKEN", "status": "error"}
    
    try:
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{WOA_API_BASE}/cgi-bin/message/send",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "touser": to_user,
                    "msgtype": msg_type,
                    "agentid": os.getenv("WPS_WOA_AGENTID", "0"),
                    "text": {"content": content} if msg_type == "text" else content,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return {"status": "sent", "errcode": data.get("errcode", -1)}
    except Exception as e:
        logger.error(f"IM send failed: {e}")
        return {"error": str(e), "status": "error"}

async def list_im_messages(count: int = 20) -> dict:
    """获取最近 IM 消息"""
    token = os.getenv("WPS_WOA_TOKEN") or os.getenv("WOA_ACCESS_TOKEN")
    if not token:
        return {"error": "未配置 WPS_WOA_TOKEN", "status": "error"}
    
    try:
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{WOA_API_BASE}/cgi-bin/message/list",
                headers={"Authorization": f"Bearer {token}"},
                params={"count": count},
            )
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        return {"error": str(e), "status": "error"}

async def create_calendar_event(
    title: str,
    start_time: str,
    end_time: str,
    attendees: list[str] | None = None,
    location: str = "",
    description: str = "",
) -> dict:
    """创建日历事件"""
    token = os.getenv("WPS_WOA_TOKEN") or os.getenv("WOA_ACCESS_TOKEN")
    if not token:
        return {"error": "未配置 WPS_WOA_TOKEN", "status": "error"}
    
    try:
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{WOA_API_BASE}/cgi-bin/calendar/add",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "calendar": {
                        "title": title,
                        "organizer": os.getenv("WPS_WOA_USERID", ""),
                        "start": start_time,
                        "end": end_time,
                        "location": location,
                        "description": description,
                        "attendees": attendees or [],
                    }
                },
            )
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        return {"error": str(e), "status": "error"}

async def list_calendar_events(start: str, end: str) -> dict:
    """获取日历事件列表"""
    token = os.getenv("WPS_WOA_TOKEN") or os.getenv("WOA_ACCESS_TOKEN")
    if not token:
        return {"error": "未配置 WPS_WOA_TOKEN", "status": "error"}
    
    try:
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{WOA_API_BASE}/cgi-bin/calendar/list",
                headers={"Authorization": f"Bearer {token}"},
                params={"start": start, "end": end},
            )
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        return {"error": str(e), "status": "error"}

async def send_email(
    to: list[str],
    subject: str,
    body: str,
    cc: list[str] | None = None,
) -> dict:
    """发送邮件"""
    token = os.getenv("WPS_WOA_TOKEN") or os.getenv("WOA_ACCESS_TOKEN")
    if not token:
        return {"error": "未配置 WPS_WOA_TOKEN", "status": "error"}
    
    try:
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{WOA_API_BASE}/cgi-bin/email/send",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "to": to,
                    "subject": subject,
                    "body": body,
                    "cc": cc or [],
                },
            )
            resp.raise_for_status()
            return {"status": "sent"}
    except Exception as e:
        return {"error": str(e), "status": "error"}

async def list_emails(folder: str = "inbox", count: int = 20) -> dict:
    """获取邮件列表"""
    token = os.getenv("WPS_WOA_TOKEN") or os.getenv("WOA_ACCESS_TOKEN")
    if not token:
        return {"error": "未配置 WPS_WOA_TOKEN", "status": "error"}
    
    try:
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{WOA_API_BASE}/cgi-bin/email/list",
                headers={"Authorization": f"Bearer {token}"},
                params={"folder": folder, "count": count},
            )
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        return {"error": str(e), "status": "error"}
