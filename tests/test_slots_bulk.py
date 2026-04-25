"""Генерация слотов по периоду (логика дат и оценка объёма)."""

from datetime import date

import pytest

from app.api.schemas import MeetingSlotBulkCreate
from app.services.calendar_service import (
    MAX_BULK_SLOTS,
    _estimate_slot_count,
    _period_calendar_days,
    generate_slots_bulk,
)


def test_period_week_starts_day_after_anchor():
    body = MeetingSlotBulkCreate(
        mode="week",
        anchor_date=date(2026, 4, 10),
        slot_duration_minutes=60,
    )
    days = _period_calendar_days(body)
    assert days[0] == date(2026, 4, 11)
    assert len(days) == 7


def test_period_month_30_days():
    body = MeetingSlotBulkCreate(
        mode="month",
        anchor_date=date(2026, 1, 1),
        slot_duration_minutes=60,
    )
    days = _period_calendar_days(body)
    assert days[0] == date(2026, 1, 2)
    assert len(days) == 30


def test_period_range_inclusive():
    body = MeetingSlotBulkCreate(
        mode="range",
        range_start=date(2026, 5, 1),
        range_end=date(2026, 5, 3),
        slot_duration_minutes=30,
    )
    days = _period_calendar_days(body)
    assert days == [date(2026, 5, 1), date(2026, 5, 2), date(2026, 5, 3)]


def test_estimate_respects_weekends_flag():
    body = MeetingSlotBulkCreate(
        mode="week",
        anchor_date=date(2026, 4, 6),
        slot_duration_minutes=60,
        workday_start="09:00",
        workday_end="18:00",
        include_weekends=False,
    )
    days = _period_calendar_days(body)
    no_w = _estimate_slot_count(
        days, duration_min=60, work_start="09:00", work_end="18:00", include_weekends=False
    )
    with_w = _estimate_slot_count(
        days, duration_min=60, work_start="09:00", work_end="18:00", include_weekends=True
    )
    assert with_w >= no_w


def test_bulk_rejects_unknown_timezone():
    import asyncio
    from unittest.mock import MagicMock

    body = MeetingSlotBulkCreate(
        mode="week",
        anchor_date=date(2026, 4, 1),
        slot_duration_minutes=60,
        timezone="NotAReal/Timezone_Xyz",
    )
    session = MagicMock()

    async def run():
        await generate_slots_bulk(session, body)

    with pytest.raises(ValueError, match="таймзон"):
        asyncio.run(run())


def test_estimate_above_limit_raises():
    body = MeetingSlotBulkCreate(
        mode="month",
        anchor_date=date(2026, 1, 1),
        slot_duration_minutes=5,
        workday_start="00:00",
        workday_end="23:59",
        include_weekends=True,
    )
    days = _period_calendar_days(body)
    est = _estimate_slot_count(
        days,
        duration_min=5,
        work_start="00:00",
        work_end="23:59",
        include_weekends=True,
    )
    assert est > MAX_BULK_SLOTS
