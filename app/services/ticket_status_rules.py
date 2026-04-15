"""Правила переходов статусов (совпадают с ticket_status_transition_allowed в PostgreSQL)."""

from __future__ import annotations

from app.db.models.ticket import TicketStatus


def owner_allowed_transitions(current: TicketStatus, new: TicketStatus) -> bool:
    if current == TicketStatus.open and new in (TicketStatus.in_progress, TicketStatus.closed):
        return True
    if current == TicketStatus.in_progress and new in (TicketStatus.open, TicketStatus.closed):
        return True
    if current == TicketStatus.closed and new == TicketStatus.open:
        return True
    return False
