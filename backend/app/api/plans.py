from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.core.security import get_current_user_id
from app.db.repository import EvidenceRepository
from app.db.session import get_user_session
from app.domain.planner import PlanCandidate, build_daily_plan

router = APIRouter(prefix="/api/v1/me/plan", tags=["plans"])
DEFAULT_BUDGET_MINUTES = 120


class PlanItemOut(BaseModel):
    id: UUID | None = None
    kind: str
    ref_id: UUID | None = None
    title: str
    est_minutes: int
    priority_score: float
    rationale: str
    status: str = "pending"
    completed_at: datetime | None = None


class DailyPlanOut(BaseModel):
    id: UUID | None
    plan_date: date
    generated_by: str
    rationale: str
    status: str
    budget_minutes: int
    total_minutes: int
    items: list[PlanItemOut]
    notices: list[str]


class PlanItemUpdate(BaseModel):
    status: Literal["completed", "skipped"]


def _repository(
    session: Annotated[AsyncSession, Depends(get_user_session)],
) -> EvidenceRepository:
    return EvidenceRepository(session)


def _notices(has_due_revisions: bool) -> list[str]:
    notices: list[str] = []
    if not has_due_revisions:
        notices.append("No due revision cards are available.")
    notices.append(
        "DSA drills, LeetCode challenges, and mock/defense slots are omitted "
        "until their real content sources are available."
    )
    return notices


@router.get("/today", response_model=DailyPlanOut)
async def get_today_plan(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> dict[str, Any]:
    today = datetime.now(UTC).date()
    existing = await repository.get_daily_plan(user_id, today)
    if existing is not None:
        items = existing["items"]
        return {
            **existing,
            "budget_minutes": DEFAULT_BUDGET_MINUTES,
            "total_minutes": sum(item["est_minutes"] for item in items),
            "notices": _notices(any(item["kind"] == "revision" for item in items)),
        }
    return {
        "id": None,
        "plan_date": today,
        "generated_by": "deterministic",
        "rationale": "No plan has been generated for today.",
        "status": "not_generated",
        "budget_minutes": DEFAULT_BUDGET_MINUTES,
        "total_minutes": 0,
        "items": [],
        "notices": _notices(False),
    }


@router.post("/regenerate", response_model=DailyPlanOut)
async def regenerate_today_plan(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> dict[str, Any]:
    today = datetime.now(UTC).date()
    due_revisions = await repository.list_due_revisions(user_id)
    candidates = [
        PlanCandidate(
            id=str(item["id"]),
            kind="revision",
            title=f"Review {item['skill_name'] or item['problem_title']}",
            est_minutes=15,
            due_revision=1.0,
            due_at=item["due_at"],
            rationale="This card is due for spaced revision.",
        )
        for item in due_revisions
    ]
    plan = build_daily_plan(candidates, budget_minutes=DEFAULT_BUDGET_MINUTES)
    await repository.save_daily_plan(user_id, today, plan)
    existing = await repository.get_daily_plan(user_id, today)
    if existing is None:
        raise RuntimeError("The daily plan was not available after it was saved.")
    return {
        **existing,
        "budget_minutes": plan.budget_minutes,
        "total_minutes": plan.total_minutes,
        "notices": _notices(bool(due_revisions)),
    }


@router.patch("/items/{item_id}", response_model=PlanItemOut)
async def update_plan_item(
    item_id: UUID,
    request: PlanItemUpdate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> dict[str, Any]:
    item, activity_complete = await repository.update_plan_item(
        user_id,
        item_id,
        request.status,
    )
    if item is None:
        raise APIError(
            status_code=404,
            code="plan_item_not_found",
            message="The requested plan item does not exist.",
        )
    if request.status == "completed" and not activity_complete:
        raise APIError(
            status_code=409,
            code="activity_incomplete",
            message="Complete the linked activity before marking this plan item complete.",
        )
    return item
