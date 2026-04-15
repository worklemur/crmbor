"""Ключи дедупликации NOTIFY (без тяжёлых зависимостей — удобно для unit-тестов)."""

from __future__ import annotations

from typing import Any


def dedupe_ticket_event_key(data: dict[str, Any]) -> str | None:
    op = data.get("op")
    tid = data.get("ticket_id")
    if not isinstance(tid, int):
        return None
    if op == "INSERT":
        return f"INS:{tid}"
    if op == "UPDATE":
        return f"UPD:{tid}:{data.get('old_status')}:{data.get('new_status')}"
    if op == "DELETE":
        return f"DEL:{tid}"
    return None
