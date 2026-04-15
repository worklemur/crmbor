from __future__ import annotations

import asyncio
import logging

import asyncpg
from aiogram import Bot
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import Settings
from app.mongo.repository import RawMessageRepository
from app.services import ticket_notifications

logger = logging.getLogger(__name__)

TICKET_EVENTS_CHANNEL = "ticket_events"
COMMENT_EVENTS_CHANNEL = "comment_events"

_NOTIFY_CONCURRENCY = 3


def _asyncpg_dsn(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


async def run_ticket_events_listener(
    *,
    settings: Settings,
    queue: asyncio.Queue[tuple[str, str]],
    stop: asyncio.Event,
) -> None:
    dsn = _asyncpg_dsn(settings.database_url)
    conn = await asyncpg.connect(dsn)
    loop = asyncio.get_running_loop()

    def _on_notify(_connection: asyncpg.Connection, _pid: int, channel: str, payload: str) -> None:
        if channel in (TICKET_EVENTS_CHANNEL, COMMENT_EVENTS_CHANNEL):
            loop.call_soon_threadsafe(queue.put_nowait, (channel, payload))

    await conn.add_listener(TICKET_EVENTS_CHANNEL, _on_notify)
    await conn.add_listener(COMMENT_EVENTS_CHANNEL, _on_notify)
    logger.info("LISTEN %s, %s started", TICKET_EVENTS_CHANNEL, COMMENT_EVENTS_CHANNEL)
    try:
        await stop.wait()
    finally:
        try:
            await conn.remove_listener(TICKET_EVENTS_CHANNEL, _on_notify)
            await conn.remove_listener(COMMENT_EVENTS_CHANNEL, _on_notify)
        except Exception:
            logger.exception("remove_listener")
        await conn.close()
        logger.info("LISTEN ticket/comment events stopped")


async def consume_ticket_events_queue(
    *,
    session_factory: async_sessionmaker,
    mongo: RawMessageRepository,
    bot: Bot | None,
    queue: asyncio.Queue[tuple[str, str]],
) -> None:
    sem = asyncio.Semaphore(_NOTIFY_CONCURRENCY)
    while True:
        channel, payload = await queue.get()
        async with sem:
            try:
                if channel == TICKET_EVENTS_CHANNEL:
                    await ticket_notifications.handle_ticket_pg_event(
                        session_factory=session_factory,
                        mongo=mongo,
                        bot=bot,
                        payload=payload,
                    )
                elif channel == COMMENT_EVENTS_CHANNEL:
                    await ticket_notifications.handle_comment_pg_event(
                        session_factory=session_factory,
                        mongo=mongo,
                        bot=bot,
                        payload=payload,
                    )
            except Exception:
                logger.exception("consume queue failed channel=%s", channel)
