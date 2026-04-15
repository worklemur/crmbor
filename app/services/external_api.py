from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings


async def fetch_external_enrichment(
    client: httpx.AsyncClient,
    settings: Settings,
    *,
    ticket_body: str,
) -> dict[str, Any] | None:
    """Опциональный вызов внешнего API (ключ и URL из env)."""
    url = (settings.external_api_url or "").strip()
    if not url:
        return None

    headers: dict[str, str] = {}
    key = (settings.external_api_key or "").strip()
    if key:
        headers["Authorization"] = f"Bearer {key}"

    try:
        response = await client.get(
            url,
            headers=headers,
            params={"q": (ticket_body or "")[:500]},
            timeout=15.0,
        )
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type:
            data = response.json()
            return data if isinstance(data, dict) else {"data": data}
        return {"text": response.text[:4000]}
    except Exception as exc:  # noqa: BLE001 — MVP: не роняем создание заявки
        return {"error": str(exc)}
