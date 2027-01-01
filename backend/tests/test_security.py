import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import Settings, assert_auth_configuration, get_settings
from app.core.errors import APIError
from app.core.security import DEMO_USER_ID, fixture_user_id, get_current_user_id


def test_fixture_auth_is_rejected_for_production_configuration() -> None:
    with pytest.raises(RuntimeError, match="forbidden in production"):
        assert_auth_configuration(Settings(app_env="production", auth_mode="fixture"))


def test_fixture_identity_requires_explicit_demo_bearer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_MODE", "fixture")
    get_settings.cache_clear()

    try:
        user_id = asyncio.run(fixture_user_id(authorization="Bearer demo"))
    finally:
        get_settings.cache_clear()

    assert user_id == DEMO_USER_ID


def test_fixture_identity_rejects_missing_bearer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_MODE", "fixture")
    get_settings.cache_clear()

    try:
        with pytest.raises(APIError) as error:
            asyncio.run(fixture_user_id(authorization=None))
    finally:
        get_settings.cache_clear()

    assert error.value.status_code == 401


def test_jwt_auth_validates_signature_issuer_audience_and_subject(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_MODE", "jwt")
    monkeypatch.setenv("SUPABASE_URL", "https://demo.supabase.co")
    get_settings.cache_clear()
    monkeypatch.setattr(
        "app.core.security._jwks_client",
        lambda _: SimpleNamespace(
            get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=public_key)
        ),
    )

    try:
        now = datetime.now(UTC)
        claims = {
            "sub": str(DEMO_USER_ID),
            "aud": "authenticated",
            "iss": "https://demo.supabase.co/auth/v1",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        }
        token = jwt.encode(claims, private_key, algorithm="RS256")
        user_id = asyncio.run(get_current_user_id(f"Bearer {token}"))

        invalid_audience = jwt.encode(
            {**claims, "aud": "anonymous"},
            private_key,
            algorithm="RS256",
        )
        with pytest.raises(APIError) as error:
            asyncio.run(get_current_user_id(f"Bearer {invalid_audience}"))
    finally:
        get_settings.cache_clear()

    assert user_id == DEMO_USER_ID
    assert error.value.status_code == 401
