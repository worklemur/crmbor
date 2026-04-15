from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.bot.keyboards import ticket_actions_markup
from app.mongo.repository import RawMessageRepository
from sqlalchemy.exc import DBAPIError

from app.services import ticket_service
from app.services.ticket_service import (
    TicketInvalidStatusTransitionError,
    TicketNotFoundError,
    TicketPermissionError,
    TicketStatus,
)

logger = logging.getLogger(__name__)

router = Router()
_CB = re.compile(r"^t:(\d+):([pco])$")
_VIEW = re.compile(r"^v:(\d+)$")
_MSG_ADMIN = re.compile(r"^m:(\d+)$")


def _action_to_status(code: str) -> TicketStatus | None:
    return {"p": TicketStatus.in_progress, "c": TicketStatus.closed, "o": TicketStatus.open}.get(code)


@router.callback_query(F.data.startswith("m:"))
async def on_message_admin_prompt(
    query: CallbackQuery,
    mongo_repo: RawMessageRepository,
) -> None:
    """Кнопка «Написать администратору» — сообщение с #id для reply (как /ticket)."""
    if query.data is None or query.from_user is None:
        await query.answer()
        return
    m = _MSG_ADMIN.match(query.data)
    if not m:
        await query.answer()
        return
    ticket_id = int(m.group(1))
    await mongo_repo.insert_bot_event(
        {
            "action": "reply_admin_prompt",
            "user_telegram_id": query.from_user.id,
            "meta": {"ticket_id": ticket_id},
            "created_at": datetime.now(timezone.utc),
        }
    )
    await query.answer()
    if query.message:
        await query.message.answer(
            f"Заявка #{ticket_id}\n\n"
            "Ответьте (Reply) на это сообщение — текст уйдёт администратору.\n"
            f"Или отправьте: /reply {ticket_id} ваш текст"
        )


@router.callback_query(F.data.startswith("v:"))
async def on_view_ticket_from_list(
    query: CallbackQuery,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
) -> None:
    """Кнопка из /my — открыть заявку в чате с ботом."""
    if query.data is None or query.from_user is None:
        await query.answer()
        return
    m = _VIEW.match(query.data)
    if not m:
        await query.answer()
        return
    ticket_id = int(m.group(1))
    try:
        async with session_factory() as session:
            t = await ticket_service.get_ticket_for_telegram_user(
                session, ticket_id, telegram_id=query.from_user.id
            )
    except TicketNotFoundError:
        await query.answer("Заявка не найдена или не ваша.", show_alert=True)
        return
    await mongo_repo.insert_bot_event(
        {
            "action": "ticket_open_inline",
            "user_telegram_id": query.from_user.id,
            "meta": {"ticket_id": ticket_id, "source": "my_list"},
            "created_at": datetime.now(timezone.utc),
        }
    )
    label = {"open": "Открыта", "in_progress": "В работе", "closed": "Закрыта"}.get(
        t.status, t.status
    )
    await query.answer()
    text = f"#{t.id} ({label})\n{t.title}\n\n{t.body[:3500]}"
    if query.message:
        await query.message.answer(text, reply_markup=ticket_actions_markup(t.id))


@router.callback_query(F.data.startswith("t:"))
async def on_ticket_callback(
    query: CallbackQuery,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
) -> None:
    if query.data is None or query.from_user is None:
        await query.answer("Некорректные данные.", show_alert=True)
        return

    m = _CB.match(query.data)
    if not m:
        await query.answer()
        return
    ticket_id = int(m.group(1))
    code = m.group(2)
    new_status = _action_to_status(code)
    if new_status is None:
        await query.answer()
        return

    try:
        async with session_factory() as session:
            ticket = await ticket_service.update_ticket_by_owner(
                session,
                ticket_id,
                owner_telegram_id=query.from_user.id,
                new_status=new_status,
            )
    except TicketNotFoundError:
        await query.answer("Заявка не найдена.", show_alert=True)
        return
    except TicketPermissionError:
        await query.answer("Недоступно для этой заявки или статуса.", show_alert=True)
        return
    except TicketInvalidStatusTransitionError:
        await query.answer("Переход статуса запрещён правилами.", show_alert=True)
        return
    except DBAPIError:
        await query.answer("Ошибка базы данных (статус).", show_alert=True)
        return
    except Exception:
        logger.exception("callback ticket update")
        await query.answer("Ошибка сервера.", show_alert=True)
        return

    await query.answer("Сохранено.")
    await mongo_repo.insert_bot_event(
        {
            "action": "callback_ticket_status",
            "user_telegram_id": query.from_user.id,
            "meta": {
                "ticket_id": ticket.id,
                "new_status": ticket.status,
                "callback_data": query.data,
            },
            "created_at": datetime.now(timezone.utc),
        }
    )
    if query.message:
        label = {"open": "Открыта", "in_progress": "В работе", "closed": "Закрыта"}.get(
            ticket.status, ticket.status
        )
        try:
            await query.message.edit_text(
                text=(
                    f"Заявка #{ticket.id}: {label}.\n"
                    "Изменения видны в админ-панели (веб). Можно снова нажать кнопку ниже."
                ),
                reply_markup=ticket_actions_markup(ticket.id),
            )
        except Exception:
            logger.exception("edit_message after callback")
