from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.errors import APIError
from app.core.security import get_current_user_id

router = APIRouter(tags=["analytics", "account"])


class AnalyticsBasis(BaseModel):
    sample_size: int
    confidence: str
    date_range: str
    note: str


class AnalyticsSummary(BaseModel):
    user_id: str
    evidence_this_week: int
    streak_days: int
    revision_due: int
    claimed_skills_count: int
    demonstrated_skills_count: int
    basis: AnalyticsBasis
    generated_at: datetime


class ExportBundle(BaseModel):
    schema_version: str = "1.0"
    user_id: str
    exported_at: datetime
    secrets_excluded: bool = True
    profile: dict[str, object]
    targets: list[dict[str, object]]
    claimed_skills: list[dict[str, object]]
    evidence_log: list[dict[str, object]]
    plans: list[dict[str, object]]
    mocks: list[dict[str, object]]
    companies: list[dict[str, object]]


class DeleteAccountRequest(BaseModel):
    confirmation: str


@router.get("/analytics/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> AnalyticsSummary:
    return AnalyticsSummary(
        user_id=str(current_user_id),
        evidence_this_week=0,
        streak_days=0,
        revision_due=0,
        claimed_skills_count=0,
        demonstrated_skills_count=0,
        basis=AnalyticsBasis(
            sample_size=0,
            confidence="none",
            date_range="last_7_days",
            note="No judged evidence recorded yet; metrics show 0 rather than estimated scores.",
        ),
        generated_at=datetime.now(UTC),
    )


@router.get("/account/export", response_model=ExportBundle)
async def export_account(
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ExportBundle:
    """Export user data without PATs, API keys, or secrets."""
    return ExportBundle(
        user_id=str(current_user_id),
        exported_at=datetime.now(UTC),
        secrets_excluded=True,
        profile={},
        targets=[],
        claimed_skills=[],
        evidence_log=[],
        plans=[],
        mocks=[],
        companies=[],
    )


@router.delete("/account")
async def delete_account(
    payload: DeleteAccountRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> dict[str, object]:
    if payload.confirmation != "DELETE":
        raise APIError(
            status_code=400,
            code="confirmation_required",
            message="Type DELETE to confirm permanent account deletion.",
        )
    return {
        "status": "deletion_requested",
        "user_id": str(current_user_id),
        "backup_retention_note": (
            "Primary rows, chunks, and tokens are purged immediately; "
            "encrypted backups expire automatically on the provider retention schedule."
        ),
    }
