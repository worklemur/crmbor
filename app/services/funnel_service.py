from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import joinedload

from app.db.models.funnel import (
    BotScenario,
    BotScenarioNode,
    LeadSession,
    ScheduledBotAction,
)
from app.db.models.traffic_channel import TrafficChannel
from app.db.models.user import User
from app.services import calendar_service, channel_service

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


async def get_default_scenario(session: AsyncSession) -> BotScenario | None:
    r = await session.execute(
        select(BotScenario).where(BotScenario.is_default.is_(True), BotScenario.is_active.is_(True)).limit(1)
    )
    return r.scalar_one_or_none()


async def fetch_node(session: AsyncSession, scenario_id: int, node_key: str) -> BotScenarioNode | None:
    r = await session.execute(
        select(BotScenarioNode).where(
            BotScenarioNode.scenario_id == scenario_id,
            BotScenarioNode.node_key == node_key,
        )
    )
    return r.scalar_one_or_none()


async def get_active_lead_session(session: AsyncSession, user_id: int) -> LeadSession | None:
    r = await session.execute(
        select(LeadSession)
        .options(joinedload(LeadSession.scenario), joinedload(LeadSession.channel))
        .where(LeadSession.user_id == user_id, LeadSession.completed_at.is_(None))
        .order_by(LeadSession.id.desc())
        .limit(1)
    )
    return r.scalar_one_or_none()


async def lead_awaiting_text_input(session: AsyncSession, telegram_id: int) -> LeadSession | None:
    """Активная сессия на ноде question_text (ожидаем свободный текст, не блокируем как question)."""
    r = await session.execute(select(User).where(User.telegram_id == telegram_id))
    u = r.scalar_one_or_none()
    if u is None:
        return None
    lead = await get_active_lead_session(session, u.id)
    if lead is None:
        return None
    node = await fetch_node(session, lead.scenario_id, lead.current_node_key)
    if node is None or node.type != "question_text":
        return None
    return lead


async def handle_question_text_answer(
    session: AsyncSession,
    *,
    lead: LeadSession,
    text: str,
    message: Message,
) -> None:
    node = await fetch_node(session, lead.scenario_id, lead.current_node_key)
    if node is None or node.type != "question_text":
        return
    p = dict(node.payload or {})
    nxt = p.get("next")
    if not nxt:
        await message.answer("Сценарий настроен некорректно (нет next).")
        return
    ctx = dict(lead.context or {})
    ctx[str(node.node_key)] = text.strip()[:4000]
    lead.context = ctx
    lead.current_node_key = str(nxt)
    await advance_funnel_until_block(session, lead, message)


async def get_lead_session_by_id(session: AsyncSession, session_id: int) -> LeadSession | None:
    return await session.get(LeadSession, session_id)


async def user_funnel_snapshot(
    session: AsyncSession,
    *,
    user_id: int,
    first_channel_id: int | None,
) -> dict[str, Any]:
    """Данные воронки для карточки пользователя в CRM."""
    first_ch = await session.get(TrafficChannel, first_channel_id) if first_channel_id else None
    r = await session.execute(
        select(LeadSession)
        .options(joinedload(LeadSession.scenario), joinedload(LeadSession.channel))
        .where(LeadSession.user_id == user_id)
        .order_by(LeadSession.id.desc())
        .limit(15)
    )
    rows = list(r.unique().scalars().all())

    def _ser(ls: LeadSession) -> dict[str, Any]:
        ch = ls.channel
        sc = ls.scenario
        return {
            "id": ls.id,
            "scenario_id": ls.scenario_id,
            "scenario_name": sc.name if sc else None,
            "current_node_key": ls.current_node_key,
            "context": dict(ls.context or {}),
            "channel_id": ls.channel_id,
            "channel_code": ch.code if ch else None,
            "channel_name": ch.name if ch else None,
            "created_at": ls.created_at.isoformat() if ls.created_at else None,
            "updated_at": ls.updated_at.isoformat() if ls.updated_at else None,
            "completed_at": ls.completed_at.isoformat() if ls.completed_at else None,
        }

    active = next((x for x in rows if x.completed_at is None), None)
    return {
        "first_channel": (
            {"id": first_ch.id, "code": first_ch.code, "name": first_ch.name} if first_ch else None
        ),
        "active_session": _ser(active) if active else None,
        "recent_sessions": [_ser(x) for x in rows],
    }


def _kb_question(lead_session_id: int, choices: list[dict[str, Any]]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for c in choices:
        cid = str(c.get("id", ""))[:32]
        rows.append(
            [
                InlineKeyboardButton(
                    text=str(c.get("label", "?"))[:64],
                    callback_data=f"f:{lead_session_id}:{cid}",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _kb_links(links: list[dict[str, Any]]) -> InlineKeyboardMarkup | None:
    if not links:
        return None
    rows = [
        [InlineKeyboardButton(text=str(l.get("text", "link"))[:64], url=str(l.get("url", ""))[:200])]
        for l in links
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _kb_slots(session: AsyncSession, lead_session_id: int, limit: int = 8) -> InlineKeyboardMarkup | None:
    slots = await calendar_service.list_available_slots(session, limit=limit)
    if not slots:
        return None
    rows: list[list[InlineKeyboardButton]] = []
    for s in slots:
        label = s.starts_at.astimezone(timezone.utc).strftime("%d.%m %H:%M")
        rows.append([InlineKeyboardButton(text=label, callback_data=f"b:{lead_session_id}:{s.id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def cancel_scheduled_for_session(session: AsyncSession, lead_session_id: int) -> None:
    r = await session.execute(
        select(ScheduledBotAction).where(
            ScheduledBotAction.lead_session_id == lead_session_id,
            ScheduledBotAction.status == "pending",
        )
    )
    for row in r.scalars().all():
        row.status = "cancelled"


async def apply_user_first_touch(
    session: AsyncSession,
    user: User,
    *,
    start_payload: str | None,
) -> None:
    if user.first_started_at is not None:
        return
    raw = (start_payload or "").strip()[:64] or None
    ch_id = await channel_service.resolve_start_channel_id(session, raw)
    user.first_start_payload = raw
    user.first_channel_id = ch_id
    user.first_started_at = datetime.now(timezone.utc)


async def ensure_lead_session(
    session: AsyncSession,
    *,
    user: User,
    channel_id: int | None,
) -> LeadSession:
    existing = await get_active_lead_session(session, user.id)
    if existing:
        return existing
    sc = await get_default_scenario(session)
    if sc is None:
        raise RuntimeError("no default scenario")
    ls = LeadSession(
        user_id=user.id,
        scenario_id=sc.id,
        current_node_key="welcome",
        context={},
        channel_id=channel_id,
    )
    session.add(ls)
    await session.flush()
    return ls


async def advance_funnel_until_block(
    session: AsyncSession,
    lead: LeadSession,
    message: Message,
) -> None:
    """Обрабатывает цепочку message/show_links/schedule/followups; останавливается на question, offer_booking, end."""
    max_steps = 25
    for _ in range(max_steps):
        node = await fetch_node(session, lead.scenario_id, lead.current_node_key)
        if node is None:
            logger.warning("missing node %s for scenario %s", lead.current_node_key, lead.scenario_id)
            break
        t = node.type
        p = dict(node.payload or {})

        if t == "message":
            text = str(p.get("text", ""))
            if text:
                await message.answer(text)
            nxt = p.get("next")
            if not nxt:
                break
            lead.current_node_key = str(nxt)
            continue

        if t == "show_links":
            text = str(p.get("text", ""))
            kb = _kb_links(list(p.get("links") or []))
            await message.answer(text, reply_markup=kb)
            nxt = p.get("next")
            if not nxt:
                break
            lead.current_node_key = str(nxt)
            continue

        if t == "question":
            text = str(p.get("text", ""))
            choices = list(p.get("choices") or [])
            await message.answer(text, reply_markup=_kb_question(lead.id, choices))
            break

        if t == "question_text":
            text = str(p.get("text", ""))
            if text:
                await message.answer(text)
            break

        if t == "schedule_followups":
            delays = list(p.get("delays_days") or [1, 3, 7])
            msgs = list(p.get("messages") or [])
            now = datetime.now(timezone.utc)
            for i, days in enumerate(delays):
                txt = msgs[i] if i < len(msgs) else "Напоминание."
                run_at = now + timedelta(days=int(days))
                session.add(
                    ScheduledBotAction(
                        lead_session_id=lead.id,
                        run_at=run_at,
                        action_kind="followup",
                        payload={"text": txt},
                        status="pending",
                    )
                )
            nxt = p.get("next")
            if nxt:
                lead.current_node_key = str(nxt)
                continue
            break

        if t == "offer_booking":
            text = str(p.get("text", "Выберите время:"))
            kb = await _kb_slots(session, lead.id)
            if kb is None:
                await message.answer(text + "\n\n(Свободных слотов пока нет — менеджер добавит в CRM.)")
                nxt = p.get("next")
                if nxt:
                    lead.current_node_key = str(nxt)
                    continue
            else:
                await message.answer(text, reply_markup=kb)
            break

        if t == "end":
            text = str(p.get("text", "Готово."))
            await message.answer(text)
            lead.completed_at = datetime.now(timezone.utc)
            await cancel_scheduled_for_session(session, lead.id)
            break

        break


async def handle_funnel_choice(
    session: AsyncSession,
    *,
    lead: LeadSession,
    choice_id: str,
    message: Message,
) -> None:
    node = await fetch_node(session, lead.scenario_id, lead.current_node_key)
    if node is None or node.type != "question":
        await message.answer("Сессия устарела. Нажмите /start.")
        return
    p = dict(node.payload or {})
    choices = list(p.get("choices") or [])
    nxt = None
    for c in choices:
        if str(c.get("id")) == choice_id:
            nxt = c.get("next")
            ctx = dict(lead.context or {})
            ctx[str(node.node_key)] = choice_id
            lead.context = ctx
            break
    if not nxt:
        await message.answer("Вариант не найден.")
        return
    lead.current_node_key = str(nxt)
    await advance_funnel_until_block(session, lead, message)


async def blocking_funnel_active(session: AsyncSession, telegram_id: int) -> bool:
    r = await session.execute(select(User).where(User.telegram_id == telegram_id))
    u = r.scalar_one_or_none()
    if u is None:
        return False
    lead = await get_active_lead_session(session, u.id)
    if lead is None:
        return False
    node = await fetch_node(session, lead.scenario_id, lead.current_node_key)
    if node is None:
        return False
    return node.type in ("question", "offer_booking")


async def process_due_scheduled(
    session_factory: async_sessionmaker,
    bot: "Bot | None",
) -> int:
    if bot is None:
        return 0
    now = datetime.now(timezone.utc)
    sent = 0
    async with session_factory() as session:
        r = await session.execute(
            select(ScheduledBotAction)
            .where(
                ScheduledBotAction.status == "pending",
                ScheduledBotAction.run_at <= now,
            )
            .limit(50)
        )
        action_ids = [x.id for x in r.scalars().all()]
    for aid in action_ids:
        async with session_factory() as s2:
            async with s2.begin():
                row = await s2.get(ScheduledBotAction, aid)
                if row is None or row.status != "pending":
                    continue
                ls = await s2.get(LeadSession, row.lead_session_id)
                if ls is None or ls.completed_at is not None:
                    row.status = "cancelled"
                    continue
                user = await s2.get(User, ls.user_id)
                if user is None:
                    row.status = "cancelled"
                    continue
                text = str((row.payload or {}).get("text", ""))
                if text:
                    try:
                        await bot.send_message(chat_id=user.telegram_id, text=text)
                    except Exception:
                        logger.exception("scheduled followup failed lead=%s", ls.id)
                row.status = "sent"
                row.sent_at = datetime.now(timezone.utc)
                sent += 1
    return sent


async def handle_booking_callback(
    session: AsyncSession,
    *,
    lead_session_id: int,
    slot_id: int,
    telegram_user_id: int,
    message: Message,
) -> None:
    lead = await get_lead_session_by_id(session, lead_session_id)
    if lead is None or lead.completed_at is not None:
        await message.answer("Сессия недоступна.")
        return
    r = await session.execute(select(User).where(User.telegram_id == telegram_user_id))
    user = r.scalar_one_or_none()
    if user is None or user.id != lead.user_id:
        await message.answer("Это не ваша сессия.")
        return
    try:
        await calendar_service.book_slot(
            session,
            slot_id=slot_id,
            user_id=user.id,
            lead_session_id=lead.id,
        )
    except calendar_service.SlotFullError:
        await message.answer("Слот уже занят. Выберите другой.")
        return
    except calendar_service.SlotNotFoundError:
        await message.answer("Слот не найден.")
        return
    await message.answer("Вы записаны. Ждём вас в указанное время.")
    node = await fetch_node(session, lead.scenario_id, lead.current_node_key)
    if node and node.type == "offer_booking":
        p = dict(node.payload or {})
        nxt = p.get("next")
        if nxt:
            lead.current_node_key = str(nxt)
            await advance_funnel_until_block(session, lead, message)
        else:
            lead.completed_at = datetime.now(timezone.utc)
            await cancel_scheduled_for_session(session, lead.id)
