"""WPS 协作路由"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from logger import logger

router = APIRouter(prefix="/api/wps-collab", tags=["wps-collab"])

class MessageRequest(BaseModel):
    to_user: str
    content: str
    msg_type: str = "text"

class CalendarRequest(BaseModel):
    title: str
    start_time: str
    end_time: str
    attendees: Optional[list[str]] = None
    location: str = ""
    description: str = ""

class EmailRequest(BaseModel):
    to: list[str]
    subject: str
    body: str
    cc: Optional[list[str]] = None

@router.post("/im/send")
async def send_im(body: MessageRequest):
    from services.wps_collab_service import send_im_message
    return await send_im_message(body.to_user, body.content, body.msg_type)

@router.get("/im/messages")
async def list_messages(count: int = 20):
    from services.wps_collab_service import list_im_messages
    return await list_im_messages(count)

@router.post("/calendar")
async def create_event(body: CalendarRequest):
    from services.wps_collab_service import create_calendar_event
    return await create_calendar_event(
        body.title, body.start_time, body.end_time,
        body.attendees, body.location, body.description,
    )

@router.get("/calendar")
async def list_events(start: str, end: str):
    from services.wps_collab_service import list_calendar_events
    return await list_calendar_events(start, end)

@router.post("/email/send")
async def send_email(body: EmailRequest):
    from services.wps_collab_service import send_email
    return await send_email(body.to, body.subject, body.body, body.cc)

@router.get("/email")
async def list_emails(folder: str = "inbox", count: int = 20):
    from services.wps_collab_service import list_emails
    return await list_emails(folder, count)
