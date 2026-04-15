from __future__ import annotations

from typing import Any, Awaitable, Callable

import httpx
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import Settings
from app.mongo.repository import RawMessageRepository


class InjectMiddleware(BaseMiddleware):
    """Прокидывает зависимости в хендлеры aiogram (аналог DI FastAPI)."""

    def __init__(
        self,
        *,
        settings: Settings,
        session_factory: async_sessionmaker,
        mongo_repo: RawMessageRepository,
        http_client: httpx.AsyncClient,
    ) -> None:
        super().__init__()
        self.settings = settings
        self.session_factory = session_factory
        self.mongo_repo = mongo_repo
        self.http_client = http_client

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        data["settings"] = self.settings
        data["session_factory"] = self.session_factory
        data["mongo_repo"] = self.mongo_repo
        data["http_client"] = self.http_client
        return await handler(event, data)
