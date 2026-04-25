from __future__ import annotations

from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.models.user import User
from app.mongo.repository import RawMessageRepository
from app.services import funnel_service

router = Router()


@router.callback_query(F.data.startswith("f:"))
async def on_funnel_choice(
    query: CallbackQuery,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
) -> None:
    if query.data is None or query.from_user is None or query.message is None:
        await query.answer()
        return
    parts = query.data.split(":", 2)
    if len(parts) != 3:
        await query.answer()
        return
    try:
        lead_id = int(parts[1])
    except ValueError:
        await query.answer()
        return
    choice_id = parts[2]
    async with session_factory() as session:
        async with session.begin():
            lead = await funnel_service.get_lead_session_by_id(session, lead_id)
            if lead is None or lead.completed_at is not None:
                await query.answer("Сессия недоступна.", show_alert=True)
                return
            ur = await session.execute(select(User).where(User.id == lead.user_id))
            u = ur.scalar_one_or_none()
            if u is None or u.telegram_id != query.from_user.id:
                await query.answer("Это не ваша сессия.", show_alert=True)
                return
            await funnel_service.handle_funnel_choice(
                session, lead=lead, choice_id=choice_id, message=query.message
            )
    await query.answer()
    await mongo_repo.insert_bot_event(
        {
            "action": "funnel_choice",
            "user_telegram_id": query.from_user.id,
            "meta": {"lead_session_id": lead_id, "choice": choice_id},
            "created_at": datetime.now(timezone.utc),
        }
    )


@router.callback_query(F.data.startswith("b:"))
async def on_book_slot(
    query: CallbackQuery,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
) -> None:
    if query.data is None or query.from_user is None or query.message is None:
        await query.answer()
        return
    parts = query.data.split(":")
    if len(parts) != 3:
        await query.answer()
        return
    try:
        lead_id = int(parts[1])
        slot_id = int(parts[2])
    except ValueError:
        await query.answer()
        return
    async with session_factory() as session:
        async with session.begin():
            await funnel_service.handle_booking_callback(
                session,
                lead_session_id=lead_id,
                slot_id=slot_id,
                telegram_user_id=query.from_user.id,
                message=query.message,
            )
    await query.answer()
    await mongo_repo.insert_bot_event(
        {
            "action": "booking_slot",
            "user_telegram_id": query.from_user.id,
            "meta": {"lead_session_id": lead_id, "slot_id": slot_id},
            "created_at": datetime.now(timezone.utc),
        }
    )
