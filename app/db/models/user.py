from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.db.models.traffic_channel import TrafficChannel
    from app.db.models.funnel import LeadSession


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    open_tickets_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_start_payload: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_channel_id: Mapped[int | None] = mapped_column(
        ForeignKey("traffic_channels.id", ondelete="SET NULL"), nullable=True
    )
    first_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tickets: Mapped[list["Ticket"]] = relationship("Ticket", back_populates="user")
    first_channel: Mapped["TrafficChannel | None"] = relationship(
        "TrafficChannel", foreign_keys=[first_channel_id]
    )
    lead_sessions: Mapped[list["LeadSession"]] = relationship(
        "LeadSession", back_populates="user", foreign_keys="LeadSession.user_id"
    )
