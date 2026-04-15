from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def ticket_actions_markup(ticket_id: int) -> InlineKeyboardMarkup:
    """Карточка заявки: статусы + ответ администратору (callback_data ≤ 64 байт)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="В работу", callback_data=f"t:{ticket_id}:p"),
                InlineKeyboardButton(text="Закрыть", callback_data=f"t:{ticket_id}:c"),
            ],
            [
                InlineKeyboardButton(text="Открыть снова", callback_data=f"t:{ticket_id}:o"),
            ],
            [
                InlineKeyboardButton(
                    text="Написать администратору",
                    callback_data=f"m:{ticket_id}",
                ),
            ],
        ]
    )


def my_tickets_inline_keyboard(tickets: Sequence[Any]) -> InlineKeyboardMarkup:
    """Список заявок из /my — нажатие открывает карточку (callback v:id)."""
    rows: list[list[InlineKeyboardButton]] = []
    for t in tickets:
        tid = int(t.id)
        st = str(t.status)[:18]
        txt = f"#{tid} · {st}"
        if len(txt) > 64:
            txt = txt[:61] + "…"
        rows.append([InlineKeyboardButton(text=txt, callback_data=f"v:{tid}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
