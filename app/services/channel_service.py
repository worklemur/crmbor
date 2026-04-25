from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.traffic_channel import TrafficChannel
from app.db.models.user import User


async def get_channel_by_code(session: AsyncSession, code: str) -> TrafficChannel | None:
    r = await session.execute(
        select(TrafficChannel).where(TrafficChannel.code == code, TrafficChannel.is_active.is_(True))
    )
    return r.scalar_one_or_none()


async def list_channels(session: AsyncSession, *, active_only: bool = False) -> list[TrafficChannel]:
    q = select(TrafficChannel).order_by(TrafficChannel.id.desc())
    if active_only:
        q = q.where(TrafficChannel.is_active.is_(True))
    return list((await session.execute(q)).scalars().all())


async def create_channel(
    session: AsyncSession, *, code: str, name: str, description: str | None = None
) -> TrafficChannel:
    row = TrafficChannel(code=code[:64], name=name[:255], description=description)
    session.add(row)
    await session.flush()
    return row


async def update_channel(
    session: AsyncSession,
    channel_id: int,
    *,
    name: str | None = None,
    description: str | None = None,
    is_active: bool | None = None,
) -> TrafficChannel | None:
    row = await session.get(TrafficChannel, channel_id)
    if row is None:
        return None
    if name is not None:
        row.name = name[:255]
    if description is not None:
        row.description = description
    if is_active is not None:
        row.is_active = is_active
    return row


async def channel_stats(session: AsyncSession) -> list[dict[str, Any]]:
    """Пользователи с first_channel_id по каналам."""
    rows = await session.execute(
        select(User.first_channel_id, func.count())
        .where(User.first_channel_id.is_not(None))
        .group_by(User.first_channel_id)
    )
    counts = {int(r[0]): int(r[1]) for r in rows.all()}
    chans = await list_channels(session)
    out: list[dict[str, Any]] = []
    for c in chans:
        out.append(
            {
                "id": c.id,
                "code": c.code,
                "name": c.name,
                "is_active": c.is_active,
                "users_first_touch": counts.get(c.id, 0),
            }
        )
    return out


async def resolve_start_channel_id(session: AsyncSession, start_payload: str | None) -> int | None:
    """Возвращает id канала: по payload, иначе канал direct."""
    direct = await session.execute(select(TrafficChannel).where(TrafficChannel.code == "direct"))
    dch = direct.scalar_one_or_none()
    if not start_payload:
        return dch.id if dch else None
    code = start_payload.strip()[:64]
    ch = await get_channel_by_code(session, code)
    if ch:
        return ch.id
    return dch.id if dch else None
