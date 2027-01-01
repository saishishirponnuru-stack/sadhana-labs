from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(tags=["health"])


class ProviderStatus(BaseModel):
    database: bool
    supabase_auth: bool
    gemini: bool
    sandbox: bool
    leetcode: bool
    github_connect: bool
    embeddings: bool


class ReadinessResponse(BaseModel):
    status: str
    app_env: str
    providers: ProviderStatus


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready", response_model=ReadinessResponse)
async def readiness() -> ReadinessResponse:
    settings = get_settings()
    sandbox_configured = (
        settings.sandbox_provider == "modal"
        and settings.modal_token_id is not None
        and settings.modal_token_secret is not None
    ) or (settings.sandbox_provider == "e2b" and settings.e2b_api_key is not None)
    return ReadinessResponse(
        status="ready",
        app_env=settings.app_env,
        providers=ProviderStatus(
            database=settings.database_url is not None,
            supabase_auth=(
                settings.supabase_url is not None
                and settings.supabase_secret_key is not None
            ),
            gemini=settings.gemini_api_key is not None,
            sandbox=sandbox_configured,
            leetcode=settings.leetcode_enabled,
            github_connect=settings.token_encryption_key is not None,
            embeddings=(
                settings.gemini_api_key is not None
                and settings.gemini_embedding_model is not None
            ),
        ),
    )
