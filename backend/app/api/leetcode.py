from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import APIError
from app.core.security import get_current_user_id
from app.db.repository import LeetCodeRepository
from app.db.session import get_internal_session, internal_session
from app.domain.leetcode import (
    AcceptedSubmission,
    DailyChallenge,
    parse_manual_import,
    validate_username,
)
from app.providers.leetcode import LeetCodeProviderError, LeetCodePublicProvider

logger = logging.getLogger("sadhana.leetcode")
router = APIRouter(prefix="/api/v1/leetcode", tags=["leetcode"])


class ConnectRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)


class AccountOut(BaseModel):
    connected: bool
    username: str | None
    sync_status: Literal["connected", "stale", "degraded", "disconnected"]
    last_synced_at: datetime | None
    streak: int
    streak_timezone: str
    latest_job: dict[str, Any] | None
    public_sync_enabled: bool
    evidence_note: str


class SyncJobOut(BaseModel):
    id: UUID
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error: str | None = None
    stats: dict[str, Any] = Field(default_factory=dict)


class SubmissionOut(BaseModel):
    submission_id: str
    title_slug: str
    title: str
    difficulty: Literal["easy", "medium", "hard"]
    accepted_at: datetime
    origin: Literal["sync", "manual", "import"]


class DailyChallengeOut(BaseModel):
    state: Literal["ready", "disabled", "unavailable"]
    enabled: bool
    challenge: DailyChallenge | None = None
    completed: bool = False
    completion_origin: str | None = None
    message: str | None = None


class DailyConfirmRequest(BaseModel):
    confirmed: Literal[True]


class ImportRequest(BaseModel):
    format: Literal["csv", "json"]
    content: str = Field(min_length=1, max_length=1_000_000)


class ImportOut(BaseModel):
    received: int
    imported: int
    duplicates: int
    evidence_created: int
    evidence_label: Literal["self-reported"]


class DisconnectOut(BaseModel):
    disconnected: bool
    evidence_retained: bool
    message: str


def _repository(
    session: Annotated[AsyncSession, Depends(get_internal_session)],
) -> LeetCodeRepository:
    return LeetCodeRepository(session)


def _account_out(
    status: dict[str, Any],
    *,
    enabled: bool,
) -> dict[str, Any]:
    return {
        **status,
        "public_sync_enabled": enabled,
        "evidence_note": "Public sync is provider-reported and does not verify username ownership. "
        "Imported or confirmed records are self-reported and lower-weight.",
    }


@router.post("/connect", response_model=AccountOut)
async def connect_leetcode(
    request: ConnectRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[LeetCodeRepository, Depends(_repository)],
) -> dict[str, Any]:
    try:
        username = validate_username(request.username)
    except ValueError as error:
        raise APIError(
            status_code=422,
            code="invalid_leetcode_username",
            message=str(error),
        ) from error
    settings = get_settings()
    await repository.connect(user_id, username, enabled=settings.leetcode_enabled)
    return _account_out(await repository.account_status(user_id), enabled=settings.leetcode_enabled)


@router.get("/status", response_model=AccountOut)
async def get_leetcode_status(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[LeetCodeRepository, Depends(_repository)],
) -> dict[str, Any]:
    return _account_out(
        await repository.account_status(user_id),
        enabled=get_settings().leetcode_enabled,
    )


@router.post("/sync", response_model=SyncJobOut, status_code=202)
async def sync_leetcode(
    background_tasks: BackgroundTasks,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> dict[str, Any]:
    if not get_settings().leetcode_enabled:
        raise APIError(
            status_code=503,
            code="leetcode_sync_disabled",
            message=(
                "Public LeetCode sync is disabled. Manual confirmation and import remain available."
            ),
        )
    try:
        async with internal_session() as session:
            job_id = await LeetCodeRepository(session).enqueue_sync(user_id)
    except LookupError as error:
        raise APIError(
            status_code=409,
            code="leetcode_not_connected",
            message=str(error),
        ) from error
    except TimeoutError as error:
        raise APIError(
            status_code=429,
            code="leetcode_sync_rate_limited",
            message=str(error),
        ) from error
    background_tasks.add_task(process_sync_job, user_id, job_id)
    return {
        "id": job_id,
        "status": "queued",
        "started_at": None,
        "finished_at": None,
        "error": None,
        "stats": {},
    }


async def process_sync_job(user_id: UUID, job_id: UUID) -> None:
    async with internal_session() as session:
        repository = LeetCodeRepository(session)
        username = await repository.claim_sync_job(user_id, job_id)
    if username is None:
        return
    if not get_settings().leetcode_enabled:
        async with internal_session() as session:
            await LeetCodeRepository(session).fail_sync(
                user_id,
                job_id,
                "leetcode_sync_disabled",
            )
        return

    try:
        submissions = await LeetCodePublicProvider().recent_accepted(username)
    except LeetCodeProviderError as error:
        async with internal_session() as session:
            await LeetCodeRepository(session).fail_sync(user_id, job_id, error.code)
        logger.warning(
            "leetcode_sync_failed",
            extra={"context": {"user_id": str(user_id), "job_id": str(job_id), "code": error.code}},
        )
        return

    async with internal_session() as session:
        stats = await LeetCodeRepository(session).complete_sync(user_id, job_id, submissions)
    logger.info(
        "leetcode_sync_completed",
        extra={"context": {"user_id": str(user_id), "job_id": str(job_id), **stats}},
    )


@router.get("/sync/{job_id}", response_model=SyncJobOut)
async def get_sync_job(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[LeetCodeRepository, Depends(_repository)],
) -> dict[str, Any]:
    job = await repository.get_sync_job(user_id, job_id)
    if job is None:
        raise APIError(
            status_code=404,
            code="leetcode_sync_job_not_found",
            message="The requested sync job does not exist.",
        )
    return job


@router.get("/daily", response_model=DailyChallengeOut)
async def get_daily_challenge(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[LeetCodeRepository, Depends(_repository)],
) -> dict[str, Any]:
    if not get_settings().leetcode_enabled:
        return {
            "state": "disabled",
            "enabled": False,
            "challenge": None,
            "completed": False,
            "completion_origin": None,
            "message": "Public challenge metadata is disabled; no challenge data is fabricated.",
        }
    challenge = await repository.get_cached_daily_challenge(user_id)
    if challenge is None:
        try:
            challenge = await LeetCodePublicProvider().daily_challenge()
        except LeetCodeProviderError as error:
            logger.warning(
                "leetcode_daily_unavailable",
                extra={"context": {"user_id": str(user_id), "code": error.code}},
            )
            return {
                "state": "unavailable",
                "enabled": True,
                "challenge": None,
                "completed": False,
                "completion_origin": None,
                "message": error.message,
            }
        await repository.save_daily_challenge(user_id, challenge)
    timezone, _ = await repository.get_activity(user_id)
    completion_origin = await repository.daily_completion(user_id, challenge, timezone)
    return {
        "state": "ready",
        "enabled": True,
        "challenge": challenge,
        "completed": completion_origin is not None,
        "completion_origin": completion_origin,
        "message": None,
    }


@router.post("/daily/confirm", response_model=ImportOut)
async def confirm_daily_challenge(
    request: DailyConfirmRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[LeetCodeRepository, Depends(_repository)],
) -> dict[str, Any]:
    if request.confirmed is not True:
        raise APIError(
            status_code=422,
            code="confirmation_required",
            message="Explicit confirmation is required to record this challenge.",
        )
    if not get_settings().leetcode_enabled:
        raise APIError(
            status_code=503,
            code="leetcode_sync_disabled",
            message="Daily challenge metadata is unavailable while public sync is disabled.",
        )
    challenge = await repository.get_cached_daily_challenge(user_id)
    if challenge is None:
        try:
            challenge = await LeetCodePublicProvider().daily_challenge()
        except LeetCodeProviderError as error:
            raise APIError(
                status_code=503,
                code=error.code,
                message=error.message,
            ) from error
    submission = AcceptedSubmission(
        submission_id=f"daily-{challenge.challenge_date.isoformat()}-{challenge.title_slug}",
        title_slug=challenge.title_slug,
        title=challenge.title,
        difficulty=challenge.difficulty,
        accepted_at=datetime.now(UTC),
    )
    created, evidence_created = await repository.record_submission(
        user_id,
        submission,
        origin="manual",
    )
    return {
        "received": 1,
        "imported": int(created),
        "duplicates": int(not created),
        "evidence_created": int(evidence_created),
        "evidence_label": "self-reported",
    }


@router.post("/import", response_model=ImportOut)
async def import_submissions(
    request: ImportRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[LeetCodeRepository, Depends(_repository)],
) -> dict[str, Any]:
    try:
        submissions = parse_manual_import(request.content, request.format)
    except ValueError as error:
        raise APIError(
            status_code=422,
            code="invalid_leetcode_import",
            message=str(error),
        ) from error

    imported = 0
    evidence_created = 0
    for submission in sorted(
        submissions,
        key=lambda item: (item.accepted_at, item.submission_id),
    ):
        created, created_evidence = await repository.record_submission(
            user_id,
            submission,
            origin="import",
        )
        imported += int(created)
        evidence_created += int(created_evidence)
    return {
        "received": len(submissions),
        "imported": imported,
        "duplicates": len(submissions) - imported,
        "evidence_created": evidence_created,
        "evidence_label": "self-reported",
    }


@router.get("/submissions", response_model=list[SubmissionOut])
async def list_submissions(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[LeetCodeRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    return await repository.list_submissions(user_id)


@router.delete("/disconnect", response_model=DisconnectOut)
async def disconnect_leetcode(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[LeetCodeRepository, Depends(_repository)],
) -> dict[str, Any]:
    disconnected = await repository.disconnect(user_id)
    return {
        "disconnected": disconnected,
        "evidence_retained": True,
        "message": (
            "Connection metadata and submission details were removed. Immutable evidence events "
            "remain in your history; use account deletion for the full data-deletion workflow."
        ),
    }
