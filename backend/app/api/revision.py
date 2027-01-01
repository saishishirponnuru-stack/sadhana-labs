from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.core.security import get_current_user_id
from app.db.drill_repository import DrillRepository
from app.db.session import get_internal_session
from app.domain.revision import RevisionRating

router = APIRouter(prefix="/api/v1/revision", tags=["revision"])


class RevisionCardOut(BaseModel):
    id: UUID
    problem_id: UUID | None
    skill_id: UUID | None
    due_at: datetime
    problem_slug: str | None
    problem_title: str | None
    difficulty: str | None
    skill_name: str | None


class ReviewRequest(BaseModel):
    rating: Literal["Again", "Hard", "Good", "Easy"]


class ReviewResponse(BaseModel):
    card_id: UUID
    rating: RevisionRating
    reviewed_at: datetime
    due_at: datetime


def _repository(
    session: Annotated[AsyncSession, Depends(get_internal_session)],
) -> DrillRepository:
    return DrillRepository(session)


@router.get("/due", response_model=list[RevisionCardOut])
async def list_due_revisions(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[DrillRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    return await repository.list_due_revisions(user_id)


@router.post("/{card_id}/review", response_model=ReviewResponse)
async def review_card(
    card_id: UUID,
    request: ReviewRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[DrillRepository, Depends(_repository)],
) -> dict[str, Any]:
    result = await repository.review_revision(
        user_id=user_id,
        card_id=card_id,
        rating=request.rating,
    )
    if result is None:
        raise APIError(404, "revision_card_not_found", "The requested revision card was not found.")
    return result
