"""
Agent X - Pydantic Schemas
Reconstructed from schemas.pyc string analysis (Python 3.12 bytecode, not fully decompilable).
"""
from __future__ import annotations
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


# ── Chat ──

class MessageRequest(BaseModel):
    content: str
    mode: str = "craft"  # craft, chat, debate
    history: list[dict] = Field(default_factory=list)
    attachments: list[str] = Field(default_factory=list)
    force_skill: Optional[str] = None
    llm_config: Optional[dict] = None


class DebateRequest(BaseModel):
    topic: str
    models: list[str] = Field(default_factory=list)
    llm_config: Optional[dict] = None


# ── Desktop ──

class DesktopActionRequest(BaseModel):
    action: str
    params: Optional[dict] = Field(default_factory=dict)


# ── Models ──

class ModelConfigCreate(BaseModel):
    name: str
    provider: str
    model_id: str
    base_url: str = ""
    api_key: str = ""
    enabled: bool = True


class ModelConfigUpdate(BaseModel):
    name: Optional[str] = None
    provider: Optional[str] = None
    model_id: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    enabled: Optional[bool] = None


class ModelTestConfig(BaseModel):
    model_id: str
    provider: str
    base_url: str = ""
    api_key: str = ""


class AllModelsResponse(BaseModel):
    cloud_models: list[dict] = Field(default_factory=list)
    ollama_models: list[dict] = Field(default_factory=list)


# ── Skills ──

class SkillInstallRequest(BaseModel):
    source_path: str
    target_source: Optional[str] = None


# ── Search ──

class SearchCategory(str, Enum):
    INTERNET = "internet"
    FINANCE = "finance"
    MEDICAL = "medical"
    LAW = "law"
    TAX = "tax"
    NEWS_CENTER = "news_center"
    WPS = "wps"
    USER = "user"


class TimeRange(str, Enum):
    PAST_DAY = "past_day"
    PAST_WEEK = "past_week"
    PAST_MONTH = "past_month"
    PAST_YEAR = "past_year"


class SearchRequest(BaseModel):
    query: str
    category: SearchCategory = SearchCategory.INTERNET
    time_range: TimeRange = TimeRange.PAST_WEEK
    top_k: int = 5
    news_center: Optional[str] = None
    news_province: Optional[str] = None


# ── Cron ──

class CronJobCreate(BaseModel):
    name: str
    schedule: str  # cron expression or interval
    command: str
    enabled: bool = True
    run_at: Optional[str] = None
    time_range: Optional[str] = None


class CronJobUpdate(BaseModel):
    name: Optional[str] = None
    schedule: Optional[str] = None
    command: Optional[str] = None
    enabled: Optional[bool] = None


# ── Knowledge ──

class KnowledgeAddRequest(BaseModel):
    content: str
    metadata: Optional[dict] = Field(default_factory=dict)
    file_path: Optional[str] = None


class KnowledgeSearchRequest(BaseModel):
    query: str
    top_k: int = 5


# ── Memory ──

class MemoryUpdateRequest(BaseModel):
    content: str


class MemorySearchRequest(BaseModel):
    query: str
    top_k: int = 5


class HistoryResponse(BaseModel):
    history: list[dict] = Field(default_factory=list)


# ── MCP ──

class MCPServerRegister(BaseModel):
    name: str
    command: str
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)


# ── Node ──

class NodeExecuteRequest(BaseModel):
    command: str
    args: list[str] = Field(default_factory=list)
    timeout: int = 300


# ── Pip ──

class PipCheckRequest(BaseModel):
    packages: list[str] = Field(default_factory=list)


class PipInstallRequest(BaseModel):
    package: str
    upgrade: bool = False


# ── Image ──

class GenerateImageRequest(BaseModel):
    prompt: str
    size: str = "1024x1024"
    quality: str = "standard"
    images: int = 1


class AnalyzeImageRequest(BaseModel):
    image_base64: Optional[str] = None
    image_path: Optional[str] = None
    prompt: str = ""


# ── Export ──

class ExportDocxRequest(BaseModel):
    content: str
    title: str = ""
    type: str = "DOCX"


# ── WPS Collab ──

class CalendarEventRequest(BaseModel):
    title: str
    start_time: str
    end_time: str
    description: Optional[str] = None
    location: Optional[str] = None
    attendees: list[str] = Field(default_factory=list)


class EmailSendRequest(BaseModel):
    to_user: str
    subject: str
    body: str
    attachments: list[str] = Field(default_factory=list)


class CollabMessageRequest(BaseModel):
    to_user: str
    message: str
    msg_type: str = "text"


# ── Response Helpers ──

class StatusResponse(BaseModel):
    status: str


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
