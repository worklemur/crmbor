from __future__ import annotations

import asyncio
import time


class CreationThrottle:
    """Простой per-user антиспам для создания заявок (asyncio + монотонное время)."""

    def __init__(self, cooldown_seconds: float = 5.0) -> None:
        self._cooldown = cooldown_seconds
        self._last: dict[int, float] = {}
        self._lock = asyncio.Lock()

    async def allow(self, telegram_id: int) -> bool:
        async with self._lock:
            now = time.monotonic()
            prev = self._last.get(telegram_id, 0.0)
            if now - prev < self._cooldown:
                return False
            self._last[telegram_id] = now
            return True


ticket_creation_throttle = CreationThrottle(5.0)
