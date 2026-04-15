"""
Отдельный процесс: только long polling Telegram (docker-сервис bot).
В этом процессе не должен быть ENABLE_PG_NOTIFY=1 — иначе дубли уведомлений с API.
"""

from __future__ import annotations

import asyncio
import logging

import httpx
from aiogram.exceptions import TelegramNetworkError
from motor.motor_asyncio import AsyncIOMotorClient

from app.bot.dispatcher import build_bot, build_dispatcher
from app.config import get_settings
from app.db.session import create_engine, create_session_factory
from app.mongo.repository import RawMessageRepository

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main_async() -> None:
    settings = get_settings()
    if not settings.bot_token:
        logger.error("Укажите BOT_TOKEN для telegram_worker.")
        return
    if settings.skip_bot:
        logger.error("Для worker задайте SKIP_BOT=0.")
        return
    if settings.enable_pg_notify:
        logger.warning("В worker рекомендуется ENABLE_PG_NOTIFY=0 (LISTEN только в API).")

    engine = create_engine(settings)
    session_factory = create_session_factory(engine)
    motor_client = AsyncIOMotorClient(settings.mongodb_url)
    mongo_repo = RawMessageRepository(motor_client[settings.mongodb_db])
    http_client = httpx.AsyncClient()

    bot = build_bot(settings)
    dp = build_dispatcher(
        settings=settings,
        session_factory=session_factory,
        mongo_repo=mongo_repo,
        http_client=http_client,
    )
    logger.info("Telegram worker: start_polling")
    try:
        await dp.start_polling(bot)
    except TelegramNetworkError as exc:
        logger.error(
            "Нет связи с Telegram API (%s). Из Docker часто не открывается api.telegram.org:443 "
            "(файрвол, провайдер, регион). Варианты: VPN на хосте, прокси в .env: TELEGRAM_PROXY=... "
            "(http://host:port или socks5://...).",
            exc,
        )
        raise
    finally:
        await http_client.aclose()
        motor_client.close()
        await engine.dispose()
        logger.info("Telegram worker: stopped")


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
