from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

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
    first_start_payload: str | None = None
    first_channel_id: int | None = None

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


class TrafficChannelCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., max_length=255)
    description: str | None = None


class TrafficChannelRead(BaseModel):
    id: int
    code: str
    name: str
    description: str | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TrafficChannelPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    is_active: bool | None = None


class MeetingSlotCreate(BaseModel):
    starts_at: datetime
    ends_at: datetime
    capacity: int = Field(default=1, ge=1, le=50)
    staff_user_id: int | None = None


class MeetingSlotBulkCreate(BaseModel):
    """Массовая генерация слотов в рабочие окна по дням."""

    mode: Literal["week", "month", "range"]
    anchor_date: date | None = None
    range_start: date | None = None
    range_end: date | None = None
    slot_duration_minutes: int = Field(..., ge=5, le=480)
    workday_start: str = Field(default="09:00", description="HH:MM")
    workday_end: str = Field(default="18:00", description="HH:MM")
    include_weekends: bool = False
    capacity: int = Field(default=1, ge=1, le=50)
    staff_user_id: int | None = None
    timezone: str = Field(default="Europe/Moscow", max_length=64)

    @model_validator(mode="after")
    def _dates_for_mode(self) -> MeetingSlotBulkCreate:
        if self.mode == "range":
            if self.range_start is None or self.range_end is None:
                raise ValueError("Для mode=range укажите range_start и range_end")
            if self.range_start > self.range_end:
                raise ValueError("range_start не может быть позже range_end")
        else:
            if self.anchor_date is None:
                raise ValueError("Для week/month укажите anchor_date")
        return self


class MeetingSlotRead(BaseModel):
    id: int
    starts_at: datetime
    ends_at: datetime
    capacity: int
    staff_user_id: int | None
    status: str
    booked: int = 0

    model_config = {"from_attributes": True}


class BookingRead(BaseModel):
    id: int
    slot_id: int
    user_id: int
    lead_session_id: int | None
    status: str
    created_at: datetime


class BookingAdminRead(BaseModel):
    """Бронь для CRM: пользователь и слот."""

    id: int
    slot_id: int
    user_id: int
    telegram_id: int
    username: str | None = None
    lead_session_id: int | None = None
    status: str
    created_at: datetime | None = None
    slot_starts_at: datetime | None = None
    slot_ends_at: datetime | None = None
    slot_status: str | None = None


class BotScenarioNodeWrite(BaseModel):
    node_key: str = Field(..., max_length=64)
    type: str = Field(..., max_length=32)
    payload: dict = Field(default_factory=dict)
    sort_order: int = 0


class BotScenarioWrite(BaseModel):
    name: str | None = None
    is_default: bool | None = None
    is_active: bool | None = None
    nodes: list[BotScenarioNodeWrite] | None = None


class BotScenarioCreate(BaseModel):
    name: str = Field(..., max_length=255)
    is_default: bool = False
    is_active: bool = True
