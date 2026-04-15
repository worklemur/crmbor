from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.db.models.ticket import TicketStatus


class TicketCreate(BaseModel):
    telegram_id: int = Field(..., description="Telegram user id")
    username: str | None = None
    title: str = Field(..., max_length=500)
    body: str


class TicketPatch(BaseModel):
    status: TicketStatus | None = None
    assignee_telegram_id: int | None = None
    version: int = Field(..., description="Ожидаемая версия заявки (оптимистичная блокировка)")


class TicketCommentCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=8000)
    internal: bool = False


class TicketNotifyUserCreate(BaseModel):
    text: str = Field(..., min_length=1, max_length=3500)


class AdminUserRead(BaseModel):
    id: int
    telegram_id: int
    username: str | None
    open_tickets_count: int

    model_config = {"from_attributes": True}


class TicketRead(BaseModel):
    id: int
    user_id: int
    title: str
    body: str
    status: str
    assignee_telegram_id: int | None
    version: int
    created_at: datetime
    updated_at: datetime
    requester_telegram_id: int
    requester_username: str | None = None

    model_config = {"from_attributes": True}


class TimelineRead(BaseModel):
    ticket_id: int
    items: list[dict]


class HealthRead(BaseModel):
    status: str = "ok"
    env: str
