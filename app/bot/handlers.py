from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import httpx
from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.bot.keyboards import my_tickets_inline_keyboard, ticket_actions_markup
from app.bot.throttle import ticket_creation_throttle
from app.config import Settings
from app.mongo.repository import RawMessageRepository
from app.services import funnel_service, ticket_service
from app.services.ticket_service import TicketNotFoundError

router = Router()

_REPLY_TICKET = re.compile(r"#(\d+)")


async def _log_bot(
    mongo_repo: RawMessageRepository,
    action: str,
    *,
    user_telegram_id: int | None,
    meta: dict[str, Any] | None = None,
) -> None:
    await mongo_repo.insert_bot_event(
        {
            "action": action,
            "user_telegram_id": user_telegram_id,
            "meta": meta or {},
            "created_at": datetime.now(timezone.utc),
        }
    )


def _message_payload(message: Message) -> dict[str, Any]:
    return {
        "message_id": message.message_id,
        "chat_id": message.chat.id,
        "date": message.date.isoformat() if message.date else None,
        "text": message.text,
        "from": {
            "id": message.from_user.id if message.from_user else None,
            "username": message.from_user.username if message.from_user else None,
        },
    }


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
    command: CommandObject,
) -> None:
    if message.from_user is None:
        await message.answer("Не удалось определить пользователя.")
        return
    start_payload = (command.args or "").strip()[:64] or None
    lead = None
    async with session_factory() as session:
        async with session.begin():
            user = await ticket_service.get_or_create_user(
                session,
                telegram_id=message.from_user.id,
                username=message.from_user.username,
            )
            await funnel_service.apply_user_first_touch(session, user, start_payload=start_payload)
            try:
                lead = await funnel_service.ensure_lead_session(
                    session, user=user, channel_id=user.first_channel_id
                )
            except RuntimeError:
                lead = None
            if lead is not None:
                await funnel_service.advance_funnel_until_block(session, lead, message)
    await _log_bot(
        mongo_repo,
        "start",
        user_telegram_id=message.from_user.id,
        meta={
            "command": "/start",
            "username": message.from_user.username,
            "start_payload": start_payload,
        },
    )
    if lead is None:
        await message.answer(
            "Привет. Отправьте текст сообщения — будет создана заявка в диспетчерской.\n"
            "Команды: /my — ваши заявки (кнопки), /ticket N — карточка, /reply N текст — сообщение администратору по заявке, "
            "ответьте на сообщение бота с #N или на ответ админа из переписки.\n"
            "Админ-панель: веб /app/"
        )


@router.message(Command("help"))
async def cmd_help(message: Message, mongo_repo: RawMessageRepository) -> None:
    if message.from_user:
        await _log_bot(
            mongo_repo,
            "help",
            user_telegram_id=message.from_user.id,
            meta={"command": "/help"},
        )
    await message.answer(
        "/start — регистрация\n"
        "/my — последние заявки (кнопки для открытия)\n"
        "/ticket N — детали заявки N (кнопка «Написать администратору»)\n"
        "/reply N ваш текст — написать администратору по заявке N\n"
        "Текст без команды — новая заявка\n"
        "Ответ на сообщение бота с #N или на ответ админа — в переписку по заявке"
    )


@router.message(Command("reply"))
async def cmd_reply(
    message: Message,
    command: CommandObject,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
) -> None:
    if message.from_user is None:
        return
    raw = (command.args or "").strip()
    if not raw:
        await message.answer(
            "Напишите администратору по заявке:\n"
            "/reply НОМЕР ваш текст\n"
            "Пример: /reply 12 Здравствуйте, когда будет готово?"
        )
        return
    parts = raw.split(maxsplit=1)
    if len(parts) < 2 or not parts[0].isdigit():
        await message.answer(
            "Укажите номер заявки и текст через пробел:\n/reply 5 Здравствуйте…"
        )
        return
    ticket_id = int(parts[0])
    body = parts[1].strip()
    if not body:
        await message.answer("Текст сообщения не может быть пустым.")
        return
    try:
        async with session_factory() as session:
            await ticket_service.add_ticket_comment_by_telegram_user(
                session,
                ticket_id=ticket_id,
                telegram_id=message.from_user.id,
                body=body,
                direction="user_to_admin",
            )
    except TicketNotFoundError:
        await message.answer("Заявка не найдена или не ваша.")
        return
    await _log_bot(
        mongo_repo,
        "user_reply_command",
        user_telegram_id=message.from_user.id,
        meta={"ticket_id": ticket_id, "command": "/reply"},
    )
    await message.answer(f"Сообщение отправлено администратору по заявке #{ticket_id}.")


@router.message(Command("my"))
async def cmd_my(
    message: Message,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
) -> None:
    if message.from_user is None:
        return
    async with session_factory() as session:
        tickets = await ticket_service.list_user_tickets(
            session, telegram_id=message.from_user.id, limit=10
        )
    await _log_bot(
        mongo_repo,
        "my_tickets",
        user_telegram_id=message.from_user.id,
        meta={"command": "/my", "count": len(tickets)},
    )
    if not tickets:
        await message.answer("У вас пока нет заявок. Отправьте текст — создадим первую.")
        return
    await message.answer(
        "Ваши заявки — нажмите кнопку, чтобы открыть заявку в этом чате:",
        reply_markup=my_tickets_inline_keyboard(tickets),
    )


@router.message(Command("ticket"))
async def cmd_ticket(
    message: Message,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
) -> None:
    if message.from_user is None or not message.text:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().isdigit():
        await message.answer("Укажите номер: /ticket 5")
        return
    tid = int(parts[1].strip())
    try:
        async with session_factory() as session:
            t = await ticket_service.get_ticket_for_telegram_user(
                session, tid, telegram_id=message.from_user.id
            )
    except TicketNotFoundError:
        await message.answer("Заявка не найдена или не ваша.")
        return
    await _log_bot(
        mongo_repo,
        "ticket_view",
        user_telegram_id=message.from_user.id,
        meta={"command": "/ticket", "ticket_id": tid},
    )
    label = {"open": "Открыта", "in_progress": "В работе", "closed": "Закрыта"}.get(
        t.status, t.status
    )
    await message.answer(
        f"#{t.id} ({label})\n{t.title}\n\n{t.body[:3500]}",
        reply_markup=ticket_actions_markup(t.id),
    )


@router.message(F.text)
async def on_text(
    message: Message,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
    http_client: httpx.AsyncClient,
    settings: Settings,
) -> None:
    if message.from_user is None or not message.text:
        return
    text_body = message.text.strip()

    if message.reply_to_message:
        rtm = message.reply_to_message
        if rtm.message_id is not None:
            async with session_factory() as session:
                parent = await ticket_service.find_admin_outbound_comment_by_tg_message(
                    session,
                    telegram_message_id=rtm.message_id,
                )
            if parent is not None:
                try:
                    async with session_factory() as session:
                        await ticket_service.add_ticket_comment_by_telegram_user(
                            session,
                            ticket_id=parent.ticket_id,
                            telegram_id=message.from_user.id,
                            body=text_body,
                            direction="user_to_admin",
                        )
                except TicketNotFoundError:
                    await message.answer("Заявка не найдена или не ваша.")
                    return
                await _log_bot(
                    mongo_repo,
                    "comment_reply_thread",
                    user_telegram_id=message.from_user.id,
                    meta={"ticket_id": parent.ticket_id, "command": "reply_admin"},
                )
                await message.answer(f"Ответ отправлен по заявке #{parent.ticket_id}.")
                return
        if rtm.text:
            m = _REPLY_TICKET.search(rtm.text)
            if m:
                ticket_id = int(m.group(1))
                try:
                    async with session_factory() as session:
                        await ticket_service.add_ticket_comment_by_telegram_user(
                            session,
                            ticket_id=ticket_id,
                            telegram_id=message.from_user.id,
                            body=text_body,
                            direction="user_to_admin",
                        )
                except TicketNotFoundError:
                    await message.answer("Заявка не найдена или не ваша.")
                    return
                await _log_bot(
                    mongo_repo,
                    "comment_reply",
                    user_telegram_id=message.from_user.id,
                    meta={"ticket_id": ticket_id, "command": "reply"},
                )
                await message.answer(f"Сообщение по заявке #{ticket_id} отправлено администратору.")
                return

    async with session_factory() as session:
        lead_text = await funnel_service.lead_awaiting_text_input(session, message.from_user.id)
        if lead_text is not None:
            async with session.begin():
                lead_reload = await funnel_service.get_lead_session_by_id(session, lead_text.id)
                if lead_reload is not None:
                    await funnel_service.handle_question_text_answer(
                        session, lead=lead_reload, text=text_body, message=message
                    )
            await _log_bot(
                mongo_repo,
                "funnel_text_answer",
                user_telegram_id=message.from_user.id,
                meta={"lead_session_id": lead_text.id},
            )
            return

    async with session_factory() as session:
        if await funnel_service.blocking_funnel_active(session, message.from_user.id):
            await message.answer(
                "Сначала выберите вариант кнопкой в сообщении выше, ответьте текстом на вопрос бота "
                "или завершите запись на слот. Новая заявка из текста будет доступна после шага воронки. "
                "/start — начать заново."
            )
            return

    if not await ticket_creation_throttle.allow(message.from_user.id):
        await message.answer("Подождите несколько секунд перед созданием следующей заявки.")
        return

    title = (text_body[:200] + "…") if len(text_body) > 200 else text_body
    async with session_factory() as session:
        try:
            ticket = await ticket_service.create_ticket(
                session,
                mongo_repo,
                http_client,
                settings,
                telegram_id=message.from_user.id,
                username=message.from_user.username,
                title=title or "Без текста",
                body=text_body,
                raw_payload=_message_payload(message),
                telegram_message_id=message.message_id,
                source="telegram",
            )
        except DBAPIError:
            await message.answer("Не удалось сохранить заявку (ошибка БД). Попробуйте позже.")
            return
    await _log_bot(
        mongo_repo,
        "ticket_created",
        user_telegram_id=message.from_user.id,
        meta={"ticket_id": ticket.id, "title": ticket.title[:120], "command": "text"},
    )
    await message.answer(
        f"Заявка создана, номер: #{ticket.id}. Кнопки ниже меняют статус с вашей стороны; "
        "ответы диспетчера приходят сюда же.",
        reply_markup=ticket_actions_markup(ticket.id),
    )
