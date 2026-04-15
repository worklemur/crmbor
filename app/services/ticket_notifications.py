from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from aiogram import Bot
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import joinedload

from app.db.models.ticket import Ticket
from app.db.models.ticket_comment import TicketComment
from app.db.models.user import User
from app.mongo.repository import RawMessageRepository
from app.services.notify_dedupe_keys import dedupe_ticket_event_key

logger = logging.getLogger(__name__)

_STATUS_LABELS = {
    "open": "Открыта",
    "in_progress": "В работе",
    "closed": "Закрыта",
}


def _status_label(code: str | None) -> str:
    if not code:
        return "—"
    return _STATUS_LABELS.get(code, code)


async def _load_ticket_user(
    session: AsyncSession, ticket_id: int
) -> tuple[Ticket, User] | None:
    result = await session.execute(
        select(Ticket).where(Ticket.id == ticket_id).options(joinedload(Ticket.user))
    )
    ticket = result.unique().scalar_one_or_none()
    if ticket is None:
        return None
    user = ticket.user
    return ticket, user


async def _claim_dedupe(session_factory: async_sessionmaker, key: str) -> bool:
    async with session_factory() as session:
        async with session.begin():
            r = await session.execute(
                text(
                    "INSERT INTO processed_ticket_events (dedupe_key) VALUES (:k) "
                    "ON CONFLICT (dedupe_key) DO NOTHING RETURNING 1 AS ok"
                ),
                {"k": key},
            )
            return r.scalar_one_or_none() is not None


async def handle_ticket_pg_event(
    *,
    session_factory: async_sessionmaker,
    mongo: RawMessageRepository,
    bot: Bot | None,
    payload: str,
) -> None:
    """Обработка события из pg_notify (JSON в payload)."""
    try:
        data: dict[str, Any] = json.loads(payload)
    except json.JSONDecodeError:
        logger.warning("Bad ticket_events payload: %s", payload[:200])
        return

    op = data.get("op")
    ticket_id = data.get("ticket_id")
    old_s = data.get("old_status")
    new_s = data.get("new_status")

    if not isinstance(ticket_id, int):
        return

    dk = dedupe_ticket_event_key(data)
    if dk is not None:
        claimed = await _claim_dedupe(session_factory, dk)
        if not claimed:
            logger.debug("Skip duplicate ticket notify: %s", dk)
            return

    mongo_doc: dict[str, Any] = {
        "type": "ticket_pg_event",
        "op": op,
        "ticket_id": ticket_id,
        "old_status": old_s,
        "new_status": new_s,
        "source": "pg_notify",
        "created_at": datetime.now(timezone.utc),
    }
    await mongo.insert_admin_event(mongo_doc)

    if op == "INSERT":
        return

    if op == "UPDATE" and bot is not None:
        async with session_factory() as session:
            row = await _load_ticket_user(session, ticket_id)
        if row is None:
            return
        _ticket, user = row
        text_msg = (
            f"Заявка #{ticket_id}: статус изменён на «{_status_label(str(new_s))}» "
            f"(было: «{_status_label(str(old_s))}»)."
        )
        try:
            await bot.send_message(chat_id=user.telegram_id, text=text_msg)
        except Exception:
            logger.exception("Telegram notify failed for ticket %s", ticket_id)

    if op == "DELETE" and bot is not None:
        uid = data.get("user_id")
        if not isinstance(uid, int):
            return
        async with session_factory() as session:
            user = await session.get(User, uid)
        if user is None:
            return
        try:
            await bot.send_message(
                chat_id=user.telegram_id,
                text=f"Заявка #{ticket_id} удалена в системе.",
            )
        except Exception:
            logger.exception("Telegram delete notify failed for ticket %s", ticket_id)


async def handle_comment_pg_event(
    *,
    session_factory: async_sessionmaker,
    mongo: RawMessageRepository,
    bot: Bot | None,
    payload: str,
) -> None:
    try:
        data: dict[str, Any] = json.loads(payload)
    except json.JSONDecodeError:
        logger.warning("Bad comment_events payload: %s", payload[:200])
        return

    if data.get("op") != "COMMENT":
        return
    comment_id = data.get("comment_id")
    ticket_id = data.get("ticket_id")
    internal = bool(data.get("internal"))
    direction = data.get("direction")
    if not isinstance(comment_id, int) or not isinstance(ticket_id, int):
        return

    key = f"CMT:{comment_id}"
    if not await _claim_dedupe(session_factory, key):
        logger.debug("Skip duplicate comment notify: %s", key)
        return

    async with session_factory() as session:
        comment = await session.get(TicketComment, comment_id)
        row = await _load_ticket_user(session, ticket_id)

    await mongo.insert_admin_event(
        {
            "type": "ticket_comment_pg_event",
            "op": "COMMENT",
            "ticket_id": ticket_id,
            "comment_id": comment_id,
            "internal": internal,
            "author_type": data.get("author_type"),
            "direction": direction,
            "source": "pg_notify",
            "created_at": datetime.now(timezone.utc),
        }
    )

    if internal or bot is None or row is None or comment is None:
        return
    if direction in ("admin_to_user", "user_to_admin"):
        return
    _ticket, user = row
    preview = (comment.body[:400] + "…") if len(comment.body) > 400 else comment.body
    try:
        await bot.send_message(
            chat_id=user.telegram_id,
            text=f"Новый комментарий к заявке #{ticket_id}:\n{preview}",
        )
    except Exception:
        logger.exception("Telegram comment notify failed ticket %s", ticket_id)
