from uuid import UUID

from fastapi import Header

from app.core.config import get_settings
from app.core.errors import APIError

DEMO_USER_ID = UUID("00000000-0000-4000-8000-000000000001")


async def fixture_user_id(
    authorization: str | None = Header(default=None),
) -> UUID:
    settings = get_settings()
    if settings.app_env == "production" or settings.auth_mode != "fixture":
        raise APIError(
            status_code=503,
            code="fixture_auth_disabled",
            message="Fixture authentication is unavailable.",
        )
    if authorization != "Bearer demo":
        raise APIError(
            status_code=401,
            code="unauthorized",
            message="A local DEMO bearer token is required.",
        )
    return DEMO_USER_ID
