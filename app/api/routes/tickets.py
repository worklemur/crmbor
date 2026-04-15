from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, status

from aiogram import Bot

from app.api.deps import DbSession, verify_admin
from app.api.schemas import (
    TicketCommentCreate,
    TicketCreate,
    TicketNotifyUserCreate,
    TicketPatch,
    TicketRead,
    TimelineRead,
)
from app.api.ticket_dto import ticket_to_read
from app.config import Settings, get_settings
from app.services import ticket_service
from app.services.ticket_service import (
    TicketInvalidStatusTransitionError,
    TicketNotFoundError,
    TicketVersionConflictError,
)

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


@router.get("", response_model=list[TicketRead], dependencies=[Depends(verify_admin)])
async def list_tickets(
    session: DbSession,
    skip: int = 0,
    limit: int = 50,
    status: str | None = None,
    user_id: int | None = None,
    from_date: date | None = None,
) -> list[TicketRead]:
    tickets = await ticket_service.list_tickets(
        session,
        skip=skip,
        limit=limit,
        status=status,
        user_id=user_id,
        from_date=from_date,
    )
    return [ticket_to_read(t) for t in tickets]


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(verify_admin)])
async def create_ticket_rest(
    request: Request,
    session: DbSession,
    body: TicketCreate,
    settings: Settings = Depends(get_settings),
) -> TicketRead:
    mongo = request.app.state.mongo_repo
    http_client = request.app.state.http_client
    ticket = await ticket_service.create_ticket(
        session,
        mongo,
        http_client,
        settings,
        telegram_id=body.telegram_id,
        username=body.username,
        title=body.title,
        body=body.body,
        raw_payload={"source": "rest", "title": body.title, "body": body.body},
        telegram_message_id=None,
        source="rest",
    )
    return ticket_to_read(ticket)


@router.get("/{ticket_id}", response_model=TicketRead, dependencies=[Depends(verify_admin)])
async def get_ticket(session: DbSession, ticket_id: int) -> TicketRead:
    try:
        ticket = await ticket_service.get_ticket(session, ticket_id)
    except TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None
    return ticket_to_read(ticket)


@router.get(
    "/{ticket_id}/timeline",
    response_model=TimelineRead,
    dependencies=[Depends(verify_admin)],
)
async def ticket_timeline(
    request: Request,
    session: DbSession,
    ticket_id: int,
) -> TimelineRead:
    try:
        data = await ticket_service.fetch_ticket_timeline(session, ticket_id)
    except TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None
    mongo = request.app.state.mongo_repo
    bot_ev = await mongo.list_bot_events_for_ticket(ticket_id, limit=80)
    for e in bot_ev:
        created = e.get("created_at")
        at = created.isoformat() if hasattr(created, "isoformat") else str(created)
        data["items"].append(
            {
                "type": "bot_event",
                "at": at,
                "action": e.get("action"),
                "meta": e.get("meta"),
            }
        )
    data["items"].sort(key=lambda x: str(x.get("at") or ""))
    return TimelineRead.model_validate(data)


@router.post(
    "/{ticket_id}/comments",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_admin)],
)
async def post_ticket_comment(
    session: DbSession,
    ticket_id: int,
    body: TicketCommentCreate,
) -> dict:
    try:
        c = await ticket_service.add_ticket_comment(
            session,
            ticket_id=ticket_id,
            body=body.body,
            author_type="admin",
            internal=body.internal,
        )
    except TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None
    return {"id": c.id, "ticket_id": c.ticket_id, "created_at": c.created_at.isoformat()}


@router.post(
    "/{ticket_id}/notify-user",
    dependencies=[Depends(verify_admin)],
)
async def notify_ticket_requester(
    request: Request,
    session: DbSession,
    ticket_id: int,
    body: TicketNotifyUserCreate,
) -> dict:
    bot: Bot | None = getattr(request.app.state, "bot", None)
    if bot is None:
        raise HTTPException(
            status_code=503,
            detail="BOT_TOKEN не настроен в этом процессе — отправка в Telegram недоступна.",
        )
    try:
        ticket = await ticket_service.get_ticket(session, ticket_id)
    except TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None
    user = ticket.user
    c = await ticket_service.add_ticket_comment(
        session,
        ticket_id=ticket_id,
        body=body.text,
        author_type="admin",
        internal=False,
        direction="admin_to_user",
        delivery_status="pending",
    )
    text_out = f"По вашей заявке #{ticket_id} администратор написал:\n\n{body.text}"
    try:
        msg = await bot.send_message(chat_id=user.telegram_id, text=text_out)
    except Exception as exc:
        await ticket_service.update_comment_delivery(
            session,
            comment_id=c.id,
            delivery_status="failed",
            delivery_error=str(exc)[:2000],
        )
        raise HTTPException(status_code=502, detail=f"Telegram: {exc}") from exc
    await ticket_service.update_comment_delivery(
        session,
        comment_id=c.id,
        delivery_status="sent",
        telegram_message_id=msg.message_id,
    )
    return {
        "id": c.id,
        "ticket_id": ticket_id,
        "delivery_status": "sent",
        "telegram_message_id": msg.message_id,
    }


@router.patch("/{ticket_id}", response_model=TicketRead, dependencies=[Depends(verify_admin)])
async def patch_ticket(session: DbSession, ticket_id: int, body: TicketPatch) -> TicketRead:
    raw = body.model_dump(exclude_unset=True)
    has_status = "status" in raw
    has_assignee = "assignee_telegram_id" in raw
    if not has_status and not has_assignee:
        raise HTTPException(status_code=400, detail="Nothing to update")
    try:
        ticket = await ticket_service.update_ticket(
            session,
            ticket_id,
            status=body.status if has_status else None,
            assignee_telegram_id=body.assignee_telegram_id if has_assignee else None,
            assignee_present=has_assignee,
            expected_version=body.version,
        )
    except TicketNotFoundError:
        raise HTTPException(status_code=404, detail="Ticket not found") from None
    except TicketVersionConflictError:
        raise HTTPException(
            status_code=409,
            detail={"code": "version_conflict", "message": "Заявку уже изменили. Обновите страницу."},
        ) from None
    except TicketInvalidStatusTransitionError:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_status_transition", "message": "Такой переход статуса запрещён."},
        ) from None
    return ticket_to_read(ticket)
