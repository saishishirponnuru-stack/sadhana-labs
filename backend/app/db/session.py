from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.errors import APIError
from app.core.security import get_current_user_id

_engines: list[AsyncEngine] = []


def _async_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if not url.startswith("postgresql+asyncpg://"):
        raise ValueError("DATABASE_URL must use PostgreSQL with asyncpg.")
    return url


@lru_cache(maxsize=4)
def _session_factory(url: str) -> async_sessionmaker[AsyncSession]:
    engine = create_async_engine(
        _async_database_url(url),
        pool_pre_ping=True,
    )
    _engines.append(engine)
    return async_sessionmaker(engine, expire_on_commit=False)


async def close_database() -> None:
    for engine in _engines:
        await engine.dispose()
    _engines.clear()
    _session_factory.cache_clear()


async def get_user_session(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> AsyncIterator[AsyncSession]:
    database_url = get_settings().database_url
    if database_url is None:
        raise APIError(
            status_code=503,
            code="database_unavailable",
            message="Database access is not configured.",
        )

    factory = _session_factory(database_url.get_secret_value())
    async with factory() as session:
        async with session.begin():
            await session.execute(text("SET LOCAL ROLE authenticated"))
            await session.execute(
                text("SELECT set_config('request.jwt.claim.sub', :user_id, true)"),
                {"user_id": str(user_id)},
            )
            yield session


async def get_plain_session() -> AsyncIterator[AsyncSession]:
    """Provide an explicitly unscoped session for trusted internal jobs only."""
    async for session in get_internal_session():
        yield session


async def get_internal_session() -> AsyncIterator[AsyncSession]:
    """Provide privileged DB access to authenticated API handlers with verified owner IDs."""
    async with internal_session() as session:
        yield session


@asynccontextmanager
async def internal_session() -> AsyncIterator[AsyncSession]:
    """Open a privileged server session; every user-owned query must bind its verified user ID."""
    database_url = get_settings().database_url
    if database_url is None:
        raise APIError(
            status_code=503,
            code="database_unavailable",
            message="Database access is not configured.",
        )
    factory = _session_factory(database_url.get_secret_value())
    async with factory() as session:
        async with session.begin():
            yield session
