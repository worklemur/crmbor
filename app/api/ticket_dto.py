from __future__ import annotations

from app.api.schemas import TicketRead
from app.db.models.ticket import Ticket


def ticket_to_read(ticket: Ticket) -> TicketRead:
    user = ticket.user
    if user is None:
        raise ValueError("Ticket.user must be loaded (joinedload)")
    return TicketRead(
        id=ticket.id,
        user_id=ticket.user_id,
        title=ticket.title,
        body=ticket.body,
        status=ticket.status,
        assignee_telegram_id=ticket.assignee_telegram_id,
        version=ticket.version,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        requester_telegram_id=int(user.telegram_id),
        requester_username=user.username,
    )
