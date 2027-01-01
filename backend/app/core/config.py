from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "Sadhana Labs API"
    auth_mode: Literal["jwt", "fixture"] = "fixture"
    cors_origins: list[str] = ["http://localhost:5173"]
    database_url: SecretStr | None = None
    supabase_url: str | None = None
    supabase_secret_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    gemini_embedding_model: str | None = None
    gemini_default_model: str | None = None
    gemini_quality_model: str | None = None
    llm_daily_budget_default: int = 40
    llm_daily_budget_quality: int = 10
    llm_max_calls_per_run: int = 3
    llm_timeout_seconds: float = 15.0
    langchain_tracing_v2: bool = False
    langchain_api_key: SecretStr | None = None
    langchain_project: str = "sadhana-labs"
    token_encryption_key: SecretStr | None = None
    modal_token_id: SecretStr | None = None
    modal_token_secret: SecretStr | None = None
    e2b_api_key: SecretStr | None = None
    enable_local_execution: bool = False
    sandbox_provider: Literal["modal", "e2b", "judge0", "local", "disabled"] = "disabled"
    leetcode_enabled: bool = False

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


def assert_auth_configuration(settings: Settings) -> None:
    if settings.app_env == "production" and settings.auth_mode == "fixture":
        raise RuntimeError("Fixture authentication is forbidden in production.")


def assert_sandbox_configuration(settings: Settings) -> None:
    if settings.sandbox_provider != "local":
        return
    if settings.app_env == "production":
        raise RuntimeError("Local sandbox execution is forbidden in production.")
    if settings.app_env != "development" or not settings.enable_local_execution:
        raise RuntimeError(
            "Local sandbox execution requires development mode and ENABLE_LOCAL_EXECUTION=true."
        )
