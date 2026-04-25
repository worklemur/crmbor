from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from zoneinfo import ZoneInfo

from app.api.schemas import MeetingSlotBulkCreate
from app.db.models.funnel import Booking, MeetingSlot
from app.db.models.user import User

MAX_BULK_SLOTS = 500


@asynccontextmanager
async def _tx(session: AsyncSession):
    if session.in_transaction():
        yield
        return
    async with session.begin():
        yield


class SlotFullError(Exception):
    pass


class SlotNotFoundError(Exception):
    pass


async def count_confirmed_bookings(session: AsyncSession, slot_id: int) -> int:
    r = await session.execute(
        select(func.count())
        .select_from(Booking)
        .where(Booking.slot_id == slot_id, Booking.status == "confirmed")
    )
    return int(r.scalar_one())


async def list_available_slots(
    session: AsyncSession,
    *,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    limit: int = 20,
) -> list[MeetingSlot]:
    now = datetime.now(timezone.utc)
    q = (
        select(MeetingSlot)
        .where(MeetingSlot.status == "open", MeetingSlot.starts_at >= (from_dt or now))
        .order_by(MeetingSlot.starts_at)
        .limit(limit * 3)
    )
    if to_dt is not None:
        q = q.where(MeetingSlot.starts_at <= to_dt)
    rows = list((await session.execute(q)).scalars().all())
    out: list[MeetingSlot] = []
    for s in rows:
        used = await count_confirmed_bookings(session, s.id)
        if used < s.capacity:
            out.append(s)
            if len(out) >= limit:
                break
    return out


async def book_slot(
    session: AsyncSession,
    *,
    slot_id: int,
    user_id: int,
    lead_session_id: int | None = None,
) -> Booking:
    async with _tx(session):
        slot = await session.execute(
            select(MeetingSlot).where(MeetingSlot.id == slot_id).with_for_update()
        )
        s = slot.scalar_one_or_none()
        if s is None or s.status != "open":
            raise SlotNotFoundError
        used = (
            await session.execute(
                select(func.count())
                .select_from(Booking)
                .where(Booking.slot_id == slot_id, Booking.status == "confirmed")
            )
        ).scalar_one()
        if int(used) >= s.capacity:
            raise SlotFullError
        b = Booking(
            slot_id=slot_id,
            user_id=user_id,
            lead_session_id=lead_session_id,
            status="confirmed",
        )
        session.add(b)
        await session.flush()
    return b


def _normalize_booking_sort(sort: str | None, order: str | None) -> tuple[str, str]:
    sk = (sort or "slot_starts_at").strip().lower()
    if sk not in ("slot_starts_at", "created_at"):
        sk = "slot_starts_at"
    od = (order or "desc").strip().lower()
    if od not in ("asc", "desc"):
        od = "desc"
    return sk, od


def _booking_admin_base_query(
    *,
    slot_id: int | None,
    slot_starts_from: datetime | None,
    slot_starts_to: datetime | None,
    user_id: int | None,
    status_filter: str | None,
    created_from: datetime | None,
):
    """status_filter: None = только confirmed; 'all' = без фильтра по статусу; иначе точное значение."""
    q = select(Booking, User, MeetingSlot).join(MeetingSlot, Booking.slot_id == MeetingSlot.id).join(
        User, Booking.user_id == User.id
    )
    if slot_id is not None:
        q = q.where(Booking.slot_id == slot_id)
    if slot_starts_from is not None:
        q = q.where(MeetingSlot.starts_at >= slot_starts_from)
    if slot_starts_to is not None:
        q = q.where(MeetingSlot.starts_at <= slot_starts_to)
    if user_id is not None:
        q = q.where(Booking.user_id == user_id)
    if created_from is not None:
        q = q.where(Booking.created_at >= created_from)
    if status_filter == "all":
        pass
    elif status_filter:
        q = q.where(Booking.status == status_filter)
    else:
        q = q.where(Booking.status == "confirmed")
    return q


async def count_bookings_admin_filtered(
    session: AsyncSession,
    *,
    slot_id: int | None = None,
    slot_starts_from: datetime | None = None,
    slot_starts_to: datetime | None = None,
    user_id: int | None = None,
    status_filter: str | None = None,
    created_from: datetime | None = None,
) -> int:
    q = select(func.count()).select_from(Booking).join(MeetingSlot, Booking.slot_id == MeetingSlot.id).join(
        User, Booking.user_id == User.id
    )
    if slot_id is not None:
        q = q.where(Booking.slot_id == slot_id)
    if slot_starts_from is not None:
        q = q.where(MeetingSlot.starts_at >= slot_starts_from)
    if slot_starts_to is not None:
        q = q.where(MeetingSlot.starts_at <= slot_starts_to)
    if user_id is not None:
        q = q.where(Booking.user_id == user_id)
    if created_from is not None:
        q = q.where(Booking.created_at >= created_from)
    if status_filter == "all":
        pass
    elif status_filter:
        q = q.where(Booking.status == status_filter)
    else:
        q = q.where(Booking.status == "confirmed")
    return int((await session.execute(q)).scalar_one())


async def list_bookings_admin_enriched(
    session: AsyncSession,
    *,
    slot_id: int | None = None,
    slot_starts_from: datetime | None = None,
    slot_starts_to: datetime | None = None,
    user_id: int | None = None,
    status_filter: str | None = None,
    created_from: datetime | None = None,
    sort: str | None = None,
    order: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[tuple[Booking, User, MeetingSlot]]:
    sk, od = _normalize_booking_sort(sort, order)
    q = _booking_admin_base_query(
        slot_id=slot_id,
        slot_starts_from=slot_starts_from,
        slot_starts_to=slot_starts_to,
        user_id=user_id,
        status_filter=status_filter,
        created_from=created_from,
    )
    col = MeetingSlot.starts_at if sk == "slot_starts_at" else Booking.created_at
    if od == "desc":
        q = q.order_by(col.desc(), Booking.id.desc())
    else:
        q = q.order_by(col.asc(), Booking.id.asc())
    cap = min(max(1, limit), 200)
    skp = max(0, skip)
    rows = await session.execute(q.offset(skp).limit(cap))
    return list(rows.all())


async def list_bookings_for_slot(
    session: AsyncSession, slot_id: int
) -> list[tuple[Booking, User, MeetingSlot]]:
    return await list_bookings_admin_enriched(
        session,
        slot_id=slot_id,
        sort="slot_starts_at",
        order="asc",
        skip=0,
        limit=200,
        status_filter="all",
    )


async def get_meeting_slot(session: AsyncSession, slot_id: int) -> MeetingSlot | None:
    return await session.get(MeetingSlot, slot_id)


async def create_slot(
    session: AsyncSession,
    *,
    starts_at: datetime,
    ends_at: datetime,
    capacity: int = 1,
    staff_user_id: int | None = None,
) -> MeetingSlot:
    row = MeetingSlot(
        starts_at=starts_at,
        ends_at=ends_at,
        capacity=max(1, capacity),
        staff_user_id=staff_user_id,
        status="open",
    )
    session.add(row)
    await session.flush()
    return row


async def list_slots_admin(
    session: AsyncSession,
    *,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
    limit: int = 200,
) -> list[tuple[MeetingSlot, int]]:
    q = select(MeetingSlot).order_by(MeetingSlot.starts_at).limit(limit)
    if from_dt is not None:
        q = q.where(MeetingSlot.starts_at >= from_dt)
    if to_dt is not None:
        q = q.where(MeetingSlot.starts_at <= to_dt)
    slots = list((await session.execute(q)).scalars().all())
    out: list[tuple[MeetingSlot, int]] = []
    for s in slots:
        c = await count_confirmed_bookings(session, s.id)
        out.append((s, c))
    return out


async def cancel_slot(session: AsyncSession, slot_id: int) -> bool:
    s = await session.get(MeetingSlot, slot_id)
    if s is None:
        return False
    s.status = "cancelled"
    return True


def _parse_hhmm(s: str) -> tuple[int, int]:
    parts = s.strip().split(":")
    if len(parts) != 2:
        raise ValueError("Время должно быть в формате HH:MM")
    return int(parts[0]), int(parts[1])


async def _open_slot_overlaps(session: AsyncSession, starts_at: datetime, ends_at: datetime) -> bool:
    r = await session.execute(
        select(func.count())
        .select_from(MeetingSlot)
        .where(
            MeetingSlot.status == "open",
            MeetingSlot.starts_at < ends_at,
            MeetingSlot.ends_at > starts_at,
        )
    )
    return int(r.scalar_one()) > 0


def _period_calendar_days(body: MeetingSlotBulkCreate) -> list[date]:
    if body.mode == "range":
        assert body.range_start is not None and body.range_end is not None
        out: list[date] = []
        cur = body.range_start
        while cur <= body.range_end:
            out.append(cur)
            cur = cur + timedelta(days=1)
        return out
    assert body.anchor_date is not None
    first = body.anchor_date + timedelta(days=1)
    if body.mode == "week":
        n = 7
    else:
        n = 30
    return [first + timedelta(days=i) for i in range(n)]


def _estimate_slot_count(
    days: list[date],
    *,
    duration_min: int,
    work_start: str,
    work_end: str,
    include_weekends: bool,
) -> int:
    wh, wm = _parse_hhmm(work_start)
    eh, em = _parse_hhmm(work_end)
    per_day_minutes = max(0, (eh * 60 + em) - (wh * 60 + wm))
    slots_per_day = per_day_minutes // duration_min if duration_min else 0
    cnt = 0
    for d in days:
        wd = d.weekday()
        if not include_weekends and wd >= 5:
            continue
        cnt += slots_per_day
    return cnt


async def generate_slots_bulk(session: AsyncSession, body: MeetingSlotBulkCreate) -> dict[str, Any]:
    """Создаёт слоты; пересечения с существующими open — skip. Лимит MAX_BULK_SLOTS."""
    try:
        tz = ZoneInfo(body.timezone)
    except Exception as e:
        raise ValueError(f"Неизвестная таймзона: {body.timezone}") from e

    days = _period_calendar_days(body)
    est = _estimate_slot_count(
        days,
        duration_min=body.slot_duration_minutes,
        work_start=body.workday_start,
        work_end=body.workday_end,
        include_weekends=body.include_weekends,
    )
    if est > MAX_BULK_SLOTS:
        raise ValueError(
            f"Оценка числа слотов ({est}) превышает лимит {MAX_BULK_SLOTS}. "
            "Сузьте период, увеличьте интервал или рабочее окно."
        )

    wh, wm = _parse_hhmm(body.workday_start)
    eh, em = _parse_hhmm(body.workday_end)
    duration = timedelta(minutes=body.slot_duration_minutes)
    created = 0
    skipped = 0
    slot_ids: list[int] = []

    for d in days:
        wd = d.weekday()
        if not body.include_weekends and wd >= 5:
            continue
        day_start = datetime(d.year, d.month, d.day, wh, wm, 0, tzinfo=tz)
        day_end = datetime(d.year, d.month, d.day, eh, em, 0, tzinfo=tz)
        if day_end <= day_start:
            continue
        cur = day_start
        while cur + duration <= day_end:
            if created + skipped >= MAX_BULK_SLOTS:
                raise ValueError(f"Достигнут лимит {MAX_BULK_SLOTS} операций за один запрос")
            st_utc = cur.astimezone(timezone.utc)
            en_utc = (cur + duration).astimezone(timezone.utc)
            if await _open_slot_overlaps(session, st_utc, en_utc):
                skipped += 1
            else:
                row = await create_slot(
                    session,
                    starts_at=st_utc,
                    ends_at=en_utc,
                    capacity=body.capacity,
                    staff_user_id=body.staff_user_id,
                )
                created += 1
                if len(slot_ids) < 80:
                    slot_ids.append(row.id)
            cur = cur + duration

    return {"created": created, "skipped": skipped, "slot_ids": slot_ids}
