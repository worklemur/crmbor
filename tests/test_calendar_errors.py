"""Исключения календаря (контракт для обработчиков брони)."""

from app.services.calendar_service import SlotFullError, SlotNotFoundError


def test_slot_errors_are_exception_subclasses():
    assert issubclass(SlotFullError, Exception)
    assert issubclass(SlotNotFoundError, Exception)
