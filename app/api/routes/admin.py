from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text

from app.api.deps import DbSession, MongoRepo, verify_admin
from app.api.schemas import AdminUserRead
from app.api.ticket_dto import ticket_to_read
from app.db.models.ticket import Ticket
from app.db.models.user import User
from app.services import ticket_service

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _oid(doc: dict[str, Any]) -> dict[str, Any]:
    out = dict(doc)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    return out


@router.get("/dashboard", dependencies=[Depends(verify_admin)])
async def admin_dashboard(session: DbSession, mongo: MongoRepo) -> dict[str, Any]:
    users_count = (await session.execute(select(func.count()).select_from(User))).scalar_one()
    tickets_total = (await session.execute(select(func.count()).select_from(Ticket))).scalar_one()
    rows = await session.execute(select(Ticket.status, func.count()).group_by(Ticket.status))
    tickets_by_status = {str(r[0]): int(r[1]) for r in rows.all()}

    view_rows = await session.execute(text("SELECT status, ticket_count FROM v_ticket_dashboard"))
    tickets_by_status_view = {str(r[0]): int(r[1]) for r in view_rows.all()}

    since = datetime.now(timezone.utc) - timedelta(hours=24)
    admin_events_24h = await mongo.count_since("admin_events", since)
    raw_messages_24h = await mongo.count_since("raw_messages", since)
    bot_events_24h = await mongo.count_since("bot_events", since)

    return {
        "users_count": int(users_count),
        "tickets_total": int(tickets_total),
        "tickets_by_status": tickets_by_status,
        "tickets_by_status_view": tickets_by_status_view,
        "last_24h": {
            "admin_events": admin_events_24h,
            "raw_messages": raw_messages_24h,
            "bot_events": bot_events_24h,
        },
    }


@router.get("/events", dependencies=[Depends(verify_admin)])
async def admin_events(
    mongo: MongoRepo,
    limit: int = 100,
    event_type: str | None = Query(None, alias="type", description="Фильтр по полю type"),
    op: str | None = Query(None, description="Фильтр по полю op (для ticket_* событий)"),
) -> list[dict[str, Any]]:
    docs = await mongo.list_admin_events(
        limit=min(limit, 500),
        event_type=event_type,
        op=op,
    )
    return [_oid(d) for d in docs]


@router.get("/bot-events", dependencies=[Depends(verify_admin)])
async def admin_bot_events(
    mongo: MongoRepo,
    limit: int = 100,
    action: str | None = Query(None, description="Фильтр по action"),
) -> list[dict[str, Any]]:
    docs = await mongo.list_bot_events(limit=min(limit, 500), action=action)
    return [_oid(d) for d in docs]


@router.get("/event-filters", dependencies=[Depends(verify_admin)])
async def admin_event_filters(mongo: MongoRepo) -> dict[str, Any]:
    """Справочники для фильтров в UI (distinct по коллекциям)."""
    return {
        "admin_event_types": await mongo.distinct_admin_event_types(),
        "admin_event_ops": await mongo.distinct_admin_event_ops(),
        "bot_actions": await mongo.distinct_bot_event_actions(),
    }


@router.get("/users", dependencies=[Depends(verify_admin)])
async def admin_list_users(
    session: DbSession,
    skip: int = 0,
    limit: int = 50,
    q: str | None = None,
) -> dict[str, Any]:
    users = await ticket_service.list_users(session, skip=skip, limit=limit, q=q)
    total = await ticket_service.count_users(session, q=q)
    return {
        "items": [AdminUserRead.model_validate(u) for u in users],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get("/users/{user_id}", dependencies=[Depends(verify_admin)])
async def admin_user_detail(session: DbSession, user_id: int) -> dict[str, Any]:
    user = await ticket_service.get_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    tickets = await ticket_service.list_tickets(session, user_id=user_id, skip=0, limit=30)
    return {
        "user": AdminUserRead.model_validate(user),
        "tickets": [ticket_to_read(t) for t in tickets],
    }
