from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, NoReturn
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.crypto import TokenEncryptionError, decrypt_token, encrypt_token
from app.core.errors import APIError
from app.core.ratelimit import limiter
from app.core.security import get_current_user_id
from app.db.github_repository import GitHubRepository, GitHubRepositoryError
from app.db.session import get_internal_session, internal_session
from app.domain.github import (
    GitHubConnectRequest,
    GitHubIndexRequest,
    GitHubRepoSummary,
    GitHubSearchRequest,
    GitHubSearchResult,
    GitHubSelectRepositoryRequest,
)
from app.providers.embeddings import EmbeddingProviderError, GeminiEmbeddingProvider
from app.providers.github import GitHubProvider, GitHubProviderError
from app.services.github_indexer import GitHubIndexer

router = APIRouter(prefix="/api/v1/github", tags=["github"])


class ConnectionStatus(BaseModel):
    connected: bool
    expires_at: datetime | None
    repositories: list[dict[str, Any]]
    note: str


class ConnectResponse(BaseModel):
    connected: bool
    login: str
    expires_at: datetime
    note: str


class SelectedRepository(BaseModel):
    id: UUID
    owner: str
    name: str
    default_branch: str | None
    indexed_sha: str | None
    status: str
    last_indexed_at: datetime | None
    file_count: int
    chunk_count: int
    excluded_count: int


class IndexJobResponse(BaseModel):
    id: UUID
    status: str
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error: str | None = None
    stats: dict[str, Any]


class SearchResponse(BaseModel):
    results: list[GitHubSearchResult]
    note: str


def _repository(
    session: Annotated[AsyncSession, Depends(get_internal_session)],
) -> GitHubRepository:
    return GitHubRepository(session)


def _settings() -> Settings:
    return get_settings()


def _raise_repository_error(error: GitHubRepositoryError) -> NoReturn:
    raise APIError(error.status_code, error.code, error.message) from error


def _raise_provider_error(error: GitHubProviderError) -> NoReturn:
    raise APIError(error.status_code, error.code, error.message) from error


def _embedding_provider(settings: Settings) -> GeminiEmbeddingProvider:
    if settings.gemini_api_key is None or settings.gemini_embedding_model is None:
        raise APIError(
            503,
            "embedding_not_configured",
            "Set GEMINI_API_KEY and GEMINI_EMBEDDING_MODEL before indexing or searching.",
        )
    return GeminiEmbeddingProvider(
        api_key=settings.gemini_api_key.get_secret_value(),
        model=settings.gemini_embedding_model,
    )


async def _connection_token(
    repository: GitHubRepository,
    user_id: UUID,
    settings: Settings,
) -> str:
    if settings.token_encryption_key is None:
        raise APIError(
            503,
            "github_encryption_not_configured",
            "Set TOKEN_ENCRYPTION_KEY before connecting a GitHub token.",
        )
    try:
        connection = await repository.connection(user_id)
        return decrypt_token(
            str(connection["encrypted_pat"]),
            settings.token_encryption_key.get_secret_value(),
        )
    except GitHubRepositoryError as error:
        _raise_repository_error(error)
    except TokenEncryptionError as error:
        raise APIError(
            503,
            "github_token_unavailable",
            "The stored GitHub token could not be decrypted. "
            "Reconnect it with the configured encryption key.",
        ) from error


@router.get("/status", response_model=ConnectionStatus)
async def github_status(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
) -> dict[str, Any]:
    connection = await repository.connection_status(user_id)
    return {
        **connection,
        "repositories": await repository.selected_repositories(user_id),
        "note": (
            "GitHub token expiry is the date you declared; "
            "access is checked by GitHub on each request."
        ),
    }


@router.post("/connect", response_model=ConnectResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def connect_github(
    request: Request,
    body: GitHubConnectRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
    settings: Annotated[Settings, Depends(_settings)],
) -> dict[str, Any]:
    if settings.token_encryption_key is None:
        raise APIError(
            503,
            "github_encryption_not_configured",
            "Set TOKEN_ENCRYPTION_KEY before connecting a GitHub token.",
        )
    token = body.pat.get_secret_value()
    try:
        login = await GitHubProvider().validate_token(token)
        encrypted = encrypt_token(
            token,
            settings.token_encryption_key.get_secret_value(),
        )
    except GitHubProviderError as error:
        _raise_provider_error(error)
    except TokenEncryptionError as error:
        raise APIError(
            503,
            "github_encryption_not_configured",
            str(error),
        ) from error
    await repository.save_connection(user_id, encrypted, body.expires_at)
    return {
        "connected": True,
        "login": login,
        "expires_at": body.expires_at,
        "note": "The declared expiry is user-provided; GitHub verifies access on every request.",
    }


@router.get("/available-repositories", response_model=list[GitHubRepoSummary])
@limiter.limit("10/minute")
async def available_repositories(
    request: Request,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
    settings: Annotated[Settings, Depends(_settings)],
) -> list[dict[str, Any]]:
    token = await _connection_token(repository, user_id, settings)
    try:
        repositories = await GitHubProvider().list_repositories(token)
    except GitHubProviderError as error:
        _raise_provider_error(error)
    return [
        {
            "id": str(repo.repository_id),
            "owner": repo.owner,
            "name": repo.name,
            "default_branch": repo.default_branch,
            "private": repo.private,
        }
        for repo in repositories
    ]


@router.get("/repositories", response_model=list[SelectedRepository])
async def selected_repositories(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    return await repository.selected_repositories(user_id)


@router.post(
    "/repositories",
    response_model=SelectedRepository,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def select_repository(
    request: Request,
    body: GitHubSelectRepositoryRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
    settings: Annotated[Settings, Depends(_settings)],
) -> dict[str, Any]:
    token = await _connection_token(repository, user_id, settings)
    try:
        remote = await GitHubProvider().get_repository(token, body.owner, body.name)
    except GitHubProviderError as error:
        _raise_provider_error(error)
    try:
        return await repository.select_repository(
            user_id,
            owner=remote.owner,
            name=remote.name,
            default_branch=remote.default_branch,
        )
    except GitHubRepositoryError as error:
        _raise_repository_error(error)


@router.post(
    "/repositories/{repo_id}/index",
    response_model=IndexJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute")
async def index_repository(
    request: Request,
    repo_id: UUID,
    body: GitHubIndexRequest,
    background_tasks: BackgroundTasks,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
    settings: Annotated[Settings, Depends(_settings)],
) -> dict[str, Any]:
    if not body.confirm_external_processing:
        raise APIError(
            400,
            "external_processing_confirmation_required",
            "Confirm that selected repository text may be sent to "
            "the configured embedding provider.",
        )
    if settings.token_encryption_key is None:
        raise APIError(
            503,
            "github_encryption_not_configured",
            "Set TOKEN_ENCRYPTION_KEY before indexing a repository.",
        )
    _embedding_provider(settings)
    await _connection_token(repository, user_id, settings)
    try:
        await repository.get_repository(user_id, repo_id)
        job_id = await repository.enqueue_index(user_id, repo_id)
        await repository.update_repository_status(user_id, repo_id, "indexing")
    except GitHubRepositoryError as error:
        _raise_repository_error(error)
    background_tasks.add_task(_run_index_job, user_id, job_id)
    return {
        "id": job_id,
        "status": "queued",
        "started_at": None,
        "finished_at": None,
        "error": None,
        "stats": {},
    }


@router.get("/jobs/{job_id}", response_model=IndexJobResponse)
async def get_index_job(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
) -> dict[str, Any]:
    job = await repository.get_index_job(user_id, job_id)
    if job is None:
        raise APIError(404, "github_job_not_found", "The indexing job was not found.")
    return job


@router.delete("/repositories/{repo_id}")
async def delete_repository(
    repo_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
) -> dict[str, bool]:
    if not await repository.remove_repository(user_id, repo_id):
        raise APIError(404, "github_repository_not_found", "The selected repository was not found.")
    return {"deleted": True}


@router.delete("/connect")
async def disconnect_github(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
) -> dict[str, Any]:
    disconnected = await repository.disconnect(user_id)
    return {
        "disconnected": disconnected,
        "message": (
            "The encrypted token, selected repositories, indexed files, and chunks were removed. "
            "Revoke the token separately in GitHub settings."
        ),
    }


@router.post("/search", response_model=SearchResponse)
@limiter.limit("10/minute")
async def search_github(
    request: Request,
    body: GitHubSearchRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GitHubRepository, Depends(_repository)],
    settings: Annotated[Settings, Depends(_settings)],
) -> dict[str, Any]:
    if not body.confirm_external_processing:
        raise APIError(
            400,
            "external_processing_confirmation_required",
            "Confirm that the search query may be sent to the configured embedding provider.",
        )
    provider = _embedding_provider(settings)
    try:
        vectors = await provider.embed([body.query])
        if len(vectors) != 1:
            raise EmbeddingProviderError(
                "embedding_invalid_response",
                "The embedding provider returned an unexpected result count.",
                502,
            )
        rows = await repository.hybrid_search(
            user_id=user_id,
            query=body.query,
            embedding=vectors[0],
            repo_id=body.repo_id,
            match_count=10,
        )
    except EmbeddingProviderError as error:
        raise APIError(error.status_code, error.code, error.message) from error
    return {
        "results": [
            {
                "chunk_id": str(row["chunk_id"]),
                "repo_id": str(row["repo_id"]),
                "owner": row["owner"],
                "name": row["name"],
                "path": row["path"],
                "start_line": row["start_line"],
                "end_line": row["end_line"],
                "content": row["content"],
                "score": row["rrf_score"],
                "commit_sha": row["source_sha"],
            }
            for row in rows
        ],
        "note": (
            "Results are retrieved only from authorized repository chunks; "
            "embeddings process the query."
        ),
    }


async def _run_index_job(user_id: UUID, job_id: UUID) -> None:
    repo_id: UUID | None = None
    try:
        async with internal_session() as session:
            repository = GitHubRepository(session)
            repo_id = await repository.claim_index_job(user_id, job_id)
            if repo_id is None:
                return
            await repository.update_repository_status(user_id, repo_id, "indexing")
        settings = get_settings()
        if settings.token_encryption_key is None:
            raise APIError(
                503,
                "github_encryption_not_configured",
                "Token encryption is not configured.",
            )
        if settings.gemini_api_key is None or settings.gemini_embedding_model is None:
            raise APIError(
                503,
                "embedding_not_configured",
                "Embedding provider configuration is incomplete.",
            )
        async with internal_session() as session:
            repository = GitHubRepository(session)
            connection = await repository.connection(user_id)
            repo = await repository.get_repository(user_id, repo_id)
            previous = await repository.indexed_files(user_id, repo_id)
        token = decrypt_token(
            str(connection["encrypted_pat"]),
            settings.token_encryption_key.get_secret_value(),
        )
        plan = await GitHubIndexer(
            GitHubProvider(),
            GeminiEmbeddingProvider(
                api_key=settings.gemini_api_key.get_secret_value(),
                model=settings.gemini_embedding_model,
            ),
        ).prepare(repo=repo, previous=previous, token=token)
        async with internal_session() as session:
            await GitHubRepository(session).persist_index(
                user_id=user_id,
                repo_id=repo_id,
                job_id=job_id,
                commit_sha=plan.commit_sha,
                files=plan.files,
                unchanged_paths=plan.unchanged_paths,
                chunks=plan.chunks,
                stats=plan.stats,
            )
    except GitHubProviderError as error:
        await _fail_index_job(user_id, job_id, repo_id, error.code)
    except EmbeddingProviderError as error:
        await _fail_index_job(user_id, job_id, repo_id, error.code)
    except (GitHubRepositoryError, TokenEncryptionError, ValueError, APIError) as error:
        code = getattr(error, "code", "github_index_failed")
        await _fail_index_job(user_id, job_id, repo_id, str(code))


async def _fail_index_job(
    user_id: UUID,
    job_id: UUID,
    repo_id: UUID | None,
    error_code: str,
) -> None:
    async with internal_session() as session:
        await GitHubRepository(session).fail_index(
            user_id,
            job_id,
            repo_id,
            error_code,
        )
