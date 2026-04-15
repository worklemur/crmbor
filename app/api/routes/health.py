from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.schemas import HealthRead
from app.config import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthRead)
async def health(settings: Settings = Depends(get_settings)) -> HealthRead:
    return HealthRead(status="ok", env=settings.app_env)
