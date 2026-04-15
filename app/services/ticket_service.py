from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Any

import httpx
from sqlalchemy import desc, func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.config import Settings
from app.db.models.audit import TicketStatusAudit
from app.db.models.ticket import Ticket, TicketStatus
from app.db.models.ticket_comment import TicketComment
from app.db.models.user import User
from app.mongo.repository import RawMessageRepository
from app.services.external_api import fetch_external_enrichment
from app.services.ticket_status_rules import owner_allowed_transitions


class TicketNotFoundError(Exception):
    pass


class TicketPermissionError(Exception):
    pass


class TicketVersionConflictError(Exception):
    """Оптимистичная блокировка: версия заявки не совпала с ожидаемой."""

    pass


class TicketInvalidStatusTransitionError(Exception):
    """Переход статуса запрещён правилами БД (триггер / CHECK)."""

    pass


@asynccontextmanager
async def _session_transaction(session: AsyncSession):
    """Сегмент с commit только если сессия ещё без транзакции (избегаем nested begin)."""
    if session.in_transaction():
        yield
        return
    async with session.begin():
        yield


async def get_or_create_user(
    session: AsyncSession,
    *,
    telegram_id: int,
    username: str | None,
) -> User:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if user:
        if username and user.username != username:
            user.username = username
        return user
    user = User(telegram_id=telegram_id, username=username)
    session.add(user)
    await session.flush()
    return user


async def create_ticket(
    session: AsyncSession,
    mongo: RawMessageRepository,
    http_client: httpx.AsyncClient,
    settings: Settings,
    *,
    telegram_id: int,
    username: str | None,
    title: str,
    body: str,
    raw_payload: dict[str, Any] | None = None,
    telegram_message_id: int | None = None,
    source: str = "telegram",
) -> Ticket:
    """
    PostgreSQL: одна транзакция (пользователь + заявка, триггеры на INSERT).
    Внешний HTTP стартует параллельно с записью в Mongo, затем при необходимости merge enrichment.
    """
    async with session.begin():
        user = await get_or_create_user(session, telegram_id=telegram_id, username=username)
        ticket = Ticket(
            user_id=user.id,
            title=title[:500],
            body=body,
            status=TicketStatus.open.value,
        )
        session.add(ticket)
        await session.flush()
        ticket_id = ticket.id

    payload = raw_payload or {"title": title, "body": body}

    enrichment_task = asyncio.create_task(
        fetch_external_enrichment(http_client, settings, ticket_body=body)
    )
    await mongo.insert_raw_message(
        ticket_id=ticket_id,
        source=source,
        telegram_message_id=telegram_message_id,
        payload=payload,
    )
    enrichment = await enrichment_task
    if enrichment is not None:
        await mongo.set_enrichment(ticket_id, enrichment)

    result = await session.execute(
        select(Ticket).where(Ticket.id == ticket_id).options(joinedload(Ticket.user))
    )
    ticket = result.unique().scalar_one_or_none()
    if ticket is None:
        raise RuntimeError("ticket missing after create")
    return ticket


async def list_tickets(
    session: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 50,
    status: str | None = None,
    user_id: int | None = None,
    from_date: date | None = None,
) -> list[Ticket]:
    q = (
        select(Ticket)
        .options(joinedload(Ticket.user))
        .order_by(desc(Ticket.created_at))
    )
    if status:
        q = q.where(Ticket.status == status)
    if user_id is not None:
        q = q.where(Ticket.user_id == user_id)
    if from_date is not None:
        q = q.where(func.date(Ticket.created_at) >= from_date)
    q = q.offset(skip).limit(min(limit, 200))
    result = await session.execute(q)
    return list(result.unique().scalars().all())


async def list_user_tickets(
    session: AsyncSession,
    *,
    telegram_id: int,
    limit: int = 10,
) -> list[Ticket]:
    result = await session.execute(
        select(Ticket)
        .options(joinedload(Ticket.user))
        .join(User, Ticket.user_id == User.id)
        .where(User.telegram_id == telegram_id)
        .order_by(desc(Ticket.created_at))
        .limit(min(limit, 50))
    )
    return list(result.unique().scalars().all())


async def get_ticket(session: AsyncSession, ticket_id: int) -> Ticket:
    result = await session.execute(
        select(Ticket).where(Ticket.id == ticket_id).options(joinedload(Ticket.user))
    )
    ticket = result.unique().scalar_one_or_none()
    if ticket is None:
        raise TicketNotFoundError
    return ticket


async def get_ticket_for_telegram_user(
    session: AsyncSession,
    ticket_id: int,
    *,
    telegram_id: int,
) -> Ticket:
    result = await session.execute(
        select(Ticket)
        .options(joinedload(Ticket.user))
        .join(User, Ticket.user_id == User.id)
        .where(Ticket.id == ticket_id, User.telegram_id == telegram_id)
    )
    ticket = result.unique().scalar_one_or_none()
    if ticket is None:
        raise TicketNotFoundError
    return ticket


def _map_dbapi_status(e: Exception) -> None:
    orig = getattr(e, "orig", None) or getattr(e, "__cause__", None)
    sqlstate = getattr(orig, "sqlstate", None) if orig is not None else None
    if sqlstate == "23514" or (orig is not None and "invalid_status_transition" in str(orig)):
        raise TicketInvalidStatusTransitionError from e


async def _ticket_with_user(session: AsyncSession, ticket_id: int) -> Ticket:
    result = await session.execute(
        select(Ticket).where(Ticket.id == ticket_id).options(joinedload(Ticket.user))
    )
    ticket = result.unique().scalar_one_or_none()
    if ticket is None:
        raise TicketNotFoundError
    return ticket


async def update_ticket(
    session: AsyncSession,
    ticket_id: int,
    *,
    status: TicketStatus | None = None,
    assignee_telegram_id: int | None = None,
    assignee_present: bool = False,
    expected_version: int,
) -> Ticket:
    try:
        async with session.begin():
            result = await session.execute(
                select(Ticket).where(Ticket.id == ticket_id).with_for_update()
            )
            ticket = result.scalar_one_or_none()
            if ticket is None:
                raise TicketNotFoundError
            if ticket.version != expected_version:
                raise TicketVersionConflictError
            if status is not None:
                ticket.status = status.value
            if assignee_present:
                ticket.assignee_telegram_id = assignee_telegram_id
    except DBAPIError as e:
        _map_dbapi_status(e)
        raise
    return await _ticket_with_user(session, ticket_id)


async def update_ticket_by_owner(
    session: AsyncSession,
    ticket_id: int,
    *,
    owner_telegram_id: int,
    new_status: TicketStatus,
) -> Ticket:
    """Смена статуса только владельцем заявки (Telegram)."""
    try:
        async with session.begin():
            result = await session.execute(
                select(Ticket).where(Ticket.id == ticket_id).with_for_update()
            )
            ticket = result.scalar_one_or_none()
            if ticket is None:
                raise TicketNotFoundError
            user = await session.get(User, ticket.user_id)
            if user is None or user.telegram_id != owner_telegram_id:
                raise TicketPermissionError
            current = TicketStatus(ticket.status)
            if not owner_allowed_transitions(current, new_status):
                raise TicketPermissionError
            ticket.status = new_status.value
    except DBAPIError as e:
        _map_dbapi_status(e)
        raise
    return await _ticket_with_user(session, ticket_id)


async def add_ticket_comment(
    session: AsyncSession,
    *,
    ticket_id: int,
    body: str,
    author_type: str,
    internal: bool = False,
    direction: str | None = None,
    delivery_status: str | None = None,
    delivery_error: str | None = None,
    telegram_message_id: int | None = None,
) -> TicketComment:
    async with _session_transaction(session):
        ticket = await session.get(Ticket, ticket_id)
        if ticket is None:
            raise TicketNotFoundError
        row = TicketComment(
            ticket_id=ticket_id,
            author_type=author_type,
            body=body,
            internal=internal,
            direction=direction,
            delivery_status=delivery_status,
            delivery_error=delivery_error,
            telegram_message_id=telegram_message_id,
        )
        session.add(row)
        await session.flush()
        cid = row.id
    c = await session.get(TicketComment, cid)
    if c is None:
        raise RuntimeError("comment missing after insert")
    return c


async def update_comment_delivery(
    session: AsyncSession,
    *,
    comment_id: int,
    delivery_status: str,
    telegram_message_id: int | None = None,
    delivery_error: str | None = None,
) -> None:
    async with _session_transaction(session):
        row = await session.get(TicketComment, comment_id)
        if row is None:
            return
        row.delivery_status = delivery_status
        row.telegram_message_id = telegram_message_id
        row.delivery_error = delivery_error


async def find_admin_outbound_comment_by_tg_message(
    session: AsyncSession,
    *,
    telegram_message_id: int,
) -> TicketComment | None:
    result = await session.execute(
        select(TicketComment).where(
            TicketComment.telegram_message_id == telegram_message_id,
            TicketComment.direction == "admin_to_user",
        )
    )
    return result.scalar_one_or_none()


async def list_users(
    session: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 50,
    q: str | None = None,
) -> list[User]:
    stmt = select(User).order_by(User.id.desc()).offset(skip).limit(min(limit, 200))
    if q and q.strip():
        term = f"%{q.strip()}%"
        try:
            tid = int(q.strip())
        except ValueError:
            tid = None
        if tid is not None:
            stmt = (
                select(User)
                .where(User.telegram_id == tid)
                .order_by(User.id.desc())
                .offset(skip)
                .limit(min(limit, 200))
            )
        else:
            stmt = (
                select(User)
                .where(User.username.ilike(term))
                .order_by(User.id.desc())
                .offset(skip)
                .limit(min(limit, 200))
            )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def count_users(session: AsyncSession, *, q: str | None = None) -> int:
    stmt = select(func.count()).select_from(User)
    if q and q.strip():
        term = f"%{q.strip()}%"
        try:
            tid = int(q.strip())
        except ValueError:
            tid = None
        if tid is not None:
            stmt = select(func.count()).select_from(User).where(User.telegram_id == tid)
        else:
            stmt = select(func.count()).select_from(User).where(User.username.ilike(term))
    result = await session.execute(stmt)
    return int(result.scalar_one())


async def get_user(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def add_ticket_comment_by_telegram_user(
    session: AsyncSession,
    *,
    ticket_id: int,
    telegram_id: int,
    body: str,
    direction: str | None = None,
) -> TicketComment:
    async with _session_transaction(session):
        result = await session.execute(
            select(Ticket)
            .join(User, Ticket.user_id == User.id)
            .where(Ticket.id == ticket_id, User.telegram_id == telegram_id)
            .with_for_update()
        )
        ticket = result.scalar_one_or_none()
        if ticket is None:
            raise TicketNotFoundError
        row = TicketComment(
            ticket_id=ticket_id,
            author_type="user",
            body=body,
            internal=False,
            direction=direction,
        )
        session.add(row)
        await session.flush()
        cid = row.id
    c = await session.get(TicketComment, cid)
    if c is None:
        raise RuntimeError("comment missing after insert")
    return c


async def fetch_ticket_timeline(
    session: AsyncSession,
    ticket_id: int,
) -> dict[str, Any]:
    """Сводка для CRM: аудит статусов + комментарии (PostgreSQL)."""
    ticket = await session.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError

    audits = (
        (
            await session.execute(
                select(TicketStatusAudit)
                .where(TicketStatusAudit.ticket_id == ticket_id)
                .order_by(TicketStatusAudit.changed_at)
            )
        )
        .scalars()
        .all()
    )
    comments = (
        (
            await session.execute(
                select(TicketComment)
                .where(TicketComment.ticket_id == ticket_id)
                .order_by(TicketComment.created_at)
            )
        )
        .scalars()
        .all()
    )

    items: list[dict[str, Any]] = []
    for a in audits:
        items.append(
            {
                "type": "status_change",
                "at": a.changed_at.isoformat() if a.changed_at else None,
                "old_status": a.old_status,
                "new_status": a.new_status,
            }
        )
    for c in comments:
        items.append(
            {
                "type": "comment",
                "at": c.created_at.isoformat() if c.created_at else None,
                "id": c.id,
                "body": c.body,
                "internal": c.internal,
                "author_type": c.author_type,
                "direction": c.direction,
                "delivery_status": c.delivery_status,
                "delivery_error": c.delivery_error,
                "telegram_message_id": c.telegram_message_id,
            }
        )
    items.sort(key=lambda x: x.get("at") or "")

    return {"ticket_id": ticket_id, "items": items}
