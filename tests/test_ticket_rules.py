"""Правила переходов статусов (синхронны с ticket_status_transition_allowed в PostgreSQL)."""

from app.db.models.ticket import TicketStatus
from app.services.ticket_status_rules import owner_allowed_transitions


def test_open_to_in_progress_and_closed():
    assert owner_allowed_transitions(TicketStatus.open, TicketStatus.in_progress)
    assert owner_allowed_transitions(TicketStatus.open, TicketStatus.closed)


def test_in_progress_to_open_and_closed():
    assert owner_allowed_transitions(TicketStatus.in_progress, TicketStatus.open)
    assert owner_allowed_transitions(TicketStatus.in_progress, TicketStatus.closed)


def test_closed_reopen():
    assert owner_allowed_transitions(TicketStatus.closed, TicketStatus.open)


def test_invalid_skips():
    assert not owner_allowed_transitions(TicketStatus.open, TicketStatus.open)
    assert not owner_allowed_transitions(TicketStatus.closed, TicketStatus.closed)
    assert not owner_allowed_transitions(TicketStatus.closed, TicketStatus.in_progress)
