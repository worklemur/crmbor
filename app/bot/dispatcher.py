from __future__ import annotations

import httpx
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.bot.callbacks import router as callbacks_router
from app.bot.funnel_callbacks import router as funnel_callbacks_router
from app.bot.handlers import router as handlers_router
from app.bot.middleware import InjectMiddleware
from app.config import Settings
from app.mongo.repository import RawMessageRepository


def build_dispatcher(
    *,
    settings: Settings,
    session_factory: async_sessionmaker,
    mongo_repo: RawMessageRepository,
    http_client: httpx.AsyncClient,
) -> Dispatcher:
    dp = Dispatcher()
    dp.update.middleware(
        InjectMiddleware(
            settings=settings,
            session_factory=session_factory,
            mongo_repo=mongo_repo,
            http_client=http_client,
        )
    )
    dp.include_router(funnel_callbacks_router)
    dp.include_router(callbacks_router)
    dp.include_router(handlers_router)
    return dp


def build_bot(settings: Settings) -> Bot:
    props = DefaultBotProperties(parse_mode=ParseMode.HTML)
    if settings.telegram_proxy:
        return Bot(
            settings.bot_token,
            default=props,
            session=AiohttpSession(proxy=settings.telegram_proxy),
        )
    return Bot(settings.bot_token, default=props)
