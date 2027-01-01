from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Header
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError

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


@lru_cache(maxsize=4)
def _jwks_client(url: str) -> PyJWKClient:
    return PyJWKClient(url, cache_keys=True, lifespan=300)


async def get_current_user_id(
    authorization: str | None = Header(default=None),
) -> UUID:
    settings = get_settings()
    if settings.auth_mode == "fixture":
        return await fixture_user_id(authorization)
    if not authorization or not authorization.startswith("Bearer "):
        raise APIError(
            status_code=401,
            code="unauthorized",
            message="A valid bearer token is required.",
        )
    if settings.supabase_url is None:
        raise APIError(
            status_code=503,
            code="auth_unavailable",
            message="JWT verification is not configured.",
        )

    issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1"
    client = _jwks_client(f"{issuer}/.well-known/jwks.json")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        signing_key = client.get_signing_key_from_jwt(token)
    except PyJWKClientConnectionError as error:
        raise APIError(
            status_code=503,
            code="auth_unavailable",
            message="The identity provider signing keys are unavailable.",
        ) from error
    except PyJWKClientError as error:
        raise APIError(
            status_code=401,
            code="unauthorized",
            message="The bearer token could not be verified.",
        ) from error

    try:
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "iat", "sub"]},
        )
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError) as error:
        raise APIError(
            status_code=401,
            code="unauthorized",
            message="The bearer token is invalid or expired.",
        ) from error
