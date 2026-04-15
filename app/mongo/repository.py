from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase


class RawMessageRepository:
    """Сырой лог сообщений бота (Motor — асинхронный API поверх PyMongo)."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._db = db
        self._col = db["raw_messages"]

    async def insert_raw_message(
        self,
        *,
        ticket_id: int,
        source: str,
        telegram_message_id: int | None,
        payload: dict[str, Any],
    ) -> None:
        doc = {
            "ticket_id": ticket_id,
            "source": source,
            "telegram_message_id": telegram_message_id,
            "payload": payload,
            "created_at": datetime.now(timezone.utc),
        }
        await self._col.insert_one(doc)

    async def set_enrichment(self, ticket_id: int, enrichment: dict[str, Any]) -> None:
        await self._col.update_one(
            {"ticket_id": ticket_id},
            {"$set": {"enrichment": enrichment}},
        )

    async def insert_admin_event(self, doc: dict[str, Any]) -> None:
        await self._db["admin_events"].insert_one(doc)

    async def insert_bot_event(self, doc: dict[str, Any]) -> None:
        await self._db["bot_events"].insert_one(doc)

    async def list_admin_events(
        self,
        *,
        limit: int = 100,
        event_type: str | None = None,
        op: str | None = None,
    ) -> list[dict[str, Any]]:
        q: dict[str, Any] = {}
        if event_type:
            q["type"] = event_type
        if op:
            q["op"] = op
        cur = self._db["admin_events"].find(q).sort("created_at", -1).limit(limit)
        return await cur.to_list(length=limit)

    async def list_bot_events(
        self, *, limit: int = 100, action: str | None = None
    ) -> list[dict[str, Any]]:
        q: dict[str, Any] = {}
        if action:
            q["action"] = action
        cur = self._db["bot_events"].find(q).sort("created_at", -1).limit(limit)
        return await cur.to_list(length=limit)

    async def distinct_admin_event_types(self) -> list[str]:
        vals = await self._db["admin_events"].distinct("type")
        return sorted(str(x) for x in vals if x is not None and str(x))

    async def distinct_admin_event_ops(self) -> list[str]:
        vals = await self._db["admin_events"].distinct("op")
        return sorted(str(x) for x in vals if x is not None and str(x))

    async def distinct_bot_event_actions(self) -> list[str]:
        vals = await self._db["bot_events"].distinct("action")
        return sorted(str(x) for x in vals if x is not None and str(x))

    async def list_bot_events_for_ticket(
        self, ticket_id: int, *, limit: int = 50
    ) -> list[dict[str, Any]]:
        cur = (
            self._db["bot_events"]
            .find({"meta.ticket_id": ticket_id})
            .sort("created_at", -1)
            .limit(limit)
        )
        return await cur.to_list(length=limit)

    async def count_since(self, collection: str, since: datetime) -> int:
        return await self._db[collection].count_documents({"created_at": {"$gte": since}})
