from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.mongo.repository import RawMessageRepository


def get_mongo_repo(request: Request) -> RawMessageRepository:
    return request.app.state.mongo_repo


async def get_db(request: Request) -> AsyncSession:
    factory = request.app.state.session_factory
    async with factory() as session:
        yield session


async def verify_admin(
    x_admin_token: Annotated[str, Header(alias="X-Admin-Token")],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    if x_admin_token != settings.admin_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin token")


DbSession = Annotated[AsyncSession, Depends(get_db)]
MongoRepo = Annotated[RawMessageRepository, Depends(get_mongo_repo)]
AdminAuth = Annotated[None, Depends(verify_admin)]
