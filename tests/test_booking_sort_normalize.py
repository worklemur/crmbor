"""Unit tests for booking list query normalization."""

from app.services.calendar_service import _normalize_booking_sort


def test_normalize_booking_sort_defaults() -> None:
    assert _normalize_booking_sort(None, None) == ("slot_starts_at", "desc")


def test_normalize_booking_sort_invalid_falls_back() -> None:
    assert _normalize_booking_sort("unknown", "sideways") == ("slot_starts_at", "desc")


def test_normalize_booking_sort_created_at_asc() -> None:
    assert _normalize_booking_sort("created_at", "ASC") == ("created_at", "asc")
