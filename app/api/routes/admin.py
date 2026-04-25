from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text

from app.api.deps import DbSession, MongoRepo, verify_admin
from app.api.schemas import (
    AdminUserRead,
    BotScenarioCreate,
    BotScenarioWrite,
    MeetingSlotBulkCreate,
    MeetingSlotCreate,
    MeetingSlotRead,
    TrafficChannelCreate,
    TrafficChannelPatch,
    TrafficChannelRead,
)
from app.api.ticket_dto import ticket_to_read
from app.db.models.funnel import Booking, LeadSession, MeetingSlot
from app.db.models.ticket import Ticket
from app.db.models.user import User
from app.services import calendar_service, channel_service, funnel_service, scenario_service, ticket_service

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _serialize_booking_admin_row(b: Booking, u: User, s: MeetingSlot) -> dict[str, Any]:
    return {
        "id": b.id,
        "slot_id": b.slot_id,
        "user_id": b.user_id,
        "telegram_id": int(u.telegram_id),
        "username": u.username,
        "lead_session_id": b.lead_session_id,
        "status": b.status,
        "created_at": b.created_at.isoformat() if b.created_at else None,
        "slot_starts_at": s.starts_at.isoformat() if s else None,
        "slot_ends_at": s.ends_at.isoformat() if s else None,
        "slot_status": s.status if s else None,
    }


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

    active_funnel = (
        await session.execute(
            select(func.count()).select_from(LeadSession).where(LeadSession.completed_at.is_(None))
        )
    ).scalar_one()
    node_rows = await session.execute(
        select(LeadSession.current_node_key, func.count())
        .where(LeadSession.completed_at.is_(None))
        .group_by(LeadSession.current_node_key)
    )
    funnel_by_node = {str(r[0]): int(r[1]) for r in node_rows.all()}
    ch_rows = await session.execute(
        select(LeadSession.channel_id, func.count())
        .where(LeadSession.completed_at.is_(None), LeadSession.channel_id.is_not(None))
        .group_by(LeadSession.channel_id)
    )
    chan_active = {int(r[0]): int(r[1]) for r in ch_rows.all()}
    chans = await channel_service.list_channels(session)
    funnel_active_by_channel = [
        {
            "id": c.id,
            "code": c.code,
            "name": c.name,
            "active_leads": chan_active.get(c.id, 0),
        }
        for c in chans
    ]

    return {
        "users_count": int(users_count),
        "tickets_total": int(tickets_total),
        "tickets_by_status": tickets_by_status,
        "tickets_by_status_view": tickets_by_status_view,
        "funnel": {
            "active_lead_sessions": int(active_funnel),
            "by_current_node": funnel_by_node,
            "active_by_channel": funnel_active_by_channel,
        },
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


@router.get("/channels", dependencies=[Depends(verify_admin)])
async def admin_list_channels(session: DbSession) -> list[TrafficChannelRead]:
    rows = await channel_service.list_channels(session)
    return [TrafficChannelRead.model_validate(r) for r in rows]


@router.post("/channels", dependencies=[Depends(verify_admin)], status_code=201)
async def admin_create_channel(session: DbSession, body: TrafficChannelCreate) -> TrafficChannelRead:
    async with session.begin():
        row = await channel_service.create_channel(
            session, code=body.code, name=body.name, description=body.description
        )
    return TrafficChannelRead.model_validate(row)


@router.patch("/channels/{channel_id}", dependencies=[Depends(verify_admin)])
async def admin_patch_channel(
    session: DbSession, channel_id: int, body: TrafficChannelPatch
) -> TrafficChannelRead:
    async with session.begin():
        row = await channel_service.update_channel(
            session,
            channel_id,
            name=body.name,
            description=body.description,
            is_active=body.is_active,
        )
    if row is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    return TrafficChannelRead.model_validate(row)


@router.get("/channels/stats", dependencies=[Depends(verify_admin)])
async def admin_channel_stats(session: DbSession) -> list[dict[str, Any]]:
    return await channel_service.channel_stats(session)


@router.get("/slots", dependencies=[Depends(verify_admin)])
async def admin_list_slots(
    session: DbSession,
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = Query(None, alias="to"),
    limit: int = 200,
) -> list[MeetingSlotRead]:
    pairs = await calendar_service.list_slots_admin(session, from_dt=from_, to_dt=to, limit=limit)
    return [
        MeetingSlotRead(
            id=s.id,
            starts_at=s.starts_at,
            ends_at=s.ends_at,
            capacity=s.capacity,
            staff_user_id=s.staff_user_id,
            status=s.status,
            booked=booked,
        )
        for s, booked in pairs
    ]


@router.post("/slots", dependencies=[Depends(verify_admin)], status_code=201)
async def admin_create_slot(session: DbSession, body: MeetingSlotCreate) -> MeetingSlotRead:
    async with session.begin():
        s = await calendar_service.create_slot(
            session,
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            capacity=body.capacity,
            staff_user_id=body.staff_user_id,
        )
    booked = await calendar_service.count_confirmed_bookings(session, s.id)
    return MeetingSlotRead(
        id=s.id,
        starts_at=s.starts_at,
        ends_at=s.ends_at,
        capacity=s.capacity,
        staff_user_id=s.staff_user_id,
        status=s.status,
        booked=booked,
    )


@router.post("/slots/bulk", dependencies=[Depends(verify_admin)])
async def admin_create_slots_bulk(session: DbSession, body: MeetingSlotBulkCreate) -> dict[str, Any]:
    try:
        async with session.begin():
            result = await calendar_service.generate_slots_bulk(session, body)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return result


@router.get("/slots/{slot_id}/bookings", dependencies=[Depends(verify_admin)])
async def admin_list_bookings_for_slot(session: DbSession, slot_id: int) -> list[dict[str, Any]]:
    slot = await calendar_service.get_meeting_slot(session, slot_id)
    if slot is None:
        raise HTTPException(status_code=404, detail="Slot not found")
    rows = await calendar_service.list_bookings_for_slot(session, slot_id)
    return [_serialize_booking_admin_row(b, u, s) for b, u, s in rows]


@router.delete("/slots/{slot_id}", dependencies=[Depends(verify_admin)])
async def admin_delete_slot(session: DbSession, slot_id: int) -> dict[str, str]:
    async with session.begin():
        ok = await calendar_service.cancel_slot(session, slot_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Slot not found")
    return {"status": "cancelled"}


@router.get("/bookings", dependencies=[Depends(verify_admin)])
async def admin_list_bookings(
    session: DbSession,
    slot_id: int | None = Query(None),
    slot_starts_from: datetime | None = Query(None),
    slot_starts_to: datetime | None = Query(None),
    user_id: int | None = Query(None),
    status: str | None = Query(
        "confirmed",
        description="confirmed | cancelled | all",
    ),
    booking_created_from: datetime | None = Query(None, description="Фильтр по created_at брони"),
    sort: str | None = Query(None, description="slot_starts_at | created_at"),
    order: str | None = Query(None, description="asc | desc"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, Any]:
    status_filter = status if status in ("all", "confirmed", "cancelled") else "confirmed"
    total = await calendar_service.count_bookings_admin_filtered(
        session,
        slot_id=slot_id,
        slot_starts_from=slot_starts_from,
        slot_starts_to=slot_starts_to,
        user_id=user_id,
        status_filter=status_filter,
        created_from=booking_created_from,
    )
    rows = await calendar_service.list_bookings_admin_enriched(
        session,
        slot_id=slot_id,
        slot_starts_from=slot_starts_from,
        slot_starts_to=slot_starts_to,
        user_id=user_id,
        status_filter=status_filter,
        created_from=booking_created_from,
        sort=sort,
        order=order,
        skip=skip,
        limit=limit,
    )
    return {
        "items": [_serialize_booking_admin_row(b, u, s) for b, u, s in rows],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get("/scenarios", dependencies=[Depends(verify_admin)])
async def admin_list_scenarios(session: DbSession) -> list[dict[str, Any]]:
    rows = await scenario_service.list_scenarios(session)
    return [{"id": r.id, "name": r.name, "is_default": r.is_default, "is_active": r.is_active} for r in rows]


@router.post("/scenarios", dependencies=[Depends(verify_admin)], status_code=201)
async def admin_create_scenario(session: DbSession, body: BotScenarioCreate) -> dict[str, Any]:
    async with session.begin():
        sc = await scenario_service.create_scenario(
            session, name=body.name, is_default=body.is_default, is_active=body.is_active
        )
    return {"id": sc.id, "name": sc.name, "is_default": sc.is_default, "is_active": sc.is_active}


@router.delete("/scenarios/{scenario_id}", dependencies=[Depends(verify_admin)])
async def admin_delete_scenario(session: DbSession, scenario_id: int) -> dict[str, str]:
    try:
        async with session.begin():
            ok = await scenario_service.delete_scenario(session, scenario_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if not ok:
        raise HTTPException(status_code=404, detail="Scenario not found")
    return {"status": "deleted"}


@router.get("/scenarios/{scenario_id}", dependencies=[Depends(verify_admin)])
async def admin_get_scenario(session: DbSession, scenario_id: int) -> dict[str, Any]:
    sc, nodes = await scenario_service.get_scenario_with_nodes(session, scenario_id)
    if sc is None:
        raise HTTPException(status_code=404, detail="Scenario not found")
    return {
        "id": sc.id,
        "name": sc.name,
        "is_default": sc.is_default,
        "is_active": sc.is_active,
        "nodes": [
            {"node_key": n.node_key, "type": n.type, "payload": n.payload, "sort_order": n.sort_order}
            for n in nodes
        ],
    }


@router.patch("/scenarios/{scenario_id}", dependencies=[Depends(verify_admin)])
async def admin_patch_scenario(session: DbSession, scenario_id: int, body: BotScenarioWrite) -> dict[str, Any]:
    try:
        async with session.begin():
            sc = await scenario_service.patch_scenario(
                session,
                scenario_id,
                name=body.name,
                is_default=body.is_default,
                is_active=body.is_active,
            )
            if sc is None:
                raise HTTPException(status_code=404, detail="Scenario not found")
            if body.nodes is not None:
                await scenario_service.replace_scenario_nodes(
                    session, scenario_id, [n.model_dump() for n in body.nodes]
                )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    sc2, nodes = await scenario_service.get_scenario_with_nodes(session, scenario_id)
    return {
        "id": sc2.id if sc2 else scenario_id,
        "name": sc2.name if sc2 else "",
        "is_default": sc2.is_default if sc2 else False,
        "is_active": sc2.is_active if sc2 else True,
        "nodes": [
            {"node_key": n.node_key, "type": n.type, "payload": n.payload, "sort_order": n.sort_order}
            for n in nodes
        ],
    }


@router.get("/users/{user_id}", dependencies=[Depends(verify_admin)])
async def admin_user_detail(session: DbSession, user_id: int) -> dict[str, Any]:
    user = await ticket_service.get_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    tickets = await ticket_service.list_tickets(session, user_id=user_id, skip=0, limit=30)
    funnel = await funnel_service.user_funnel_snapshot(
        session, user_id=user_id, first_channel_id=user.first_channel_id
    )
    return {
        "user": AdminUserRead.model_validate(user),
        "tickets": [ticket_to_read(t) for t in tickets],
        "funnel": funnel,
    }
