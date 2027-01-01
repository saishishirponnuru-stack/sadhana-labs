import asyncio

import pytest

from app.core.config import Settings, assert_auth_configuration, get_settings
from app.core.errors import APIError
from app.core.security import DEMO_USER_ID, fixture_user_id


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
