from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.core.security import get_current_user_id
from app.db.repository import EvidenceRepository
from app.db.session import get_user_session

router = APIRouter(prefix="/api/v1", tags=["skills"])


class SkillOut(BaseModel):
    id: UUID
    slug: str
    name: str
    category: str
    half_life_days: int


class UserSkillOut(SkillOut):
    claimed_level: int | None
    claimed_at: datetime | None
    demonstrated: float | None
    confidence: float
    evidence_count: int
    last_evidence_at: datetime | None
    gap: float | None
    model_version: str
    evidence_basis: str


class EvidenceOut(BaseModel):
    id: UUID
    source: str
    score: float
    weight: float
    difficulty: str
    integrity_flags: dict[str, Any]
    source_ref: str
    occurred_at: datetime
    created_at: datetime
    supersedes_id: UUID | None
    superseded: bool


class ClaimedSkillUpdate(BaseModel):
    skill_id: UUID
    claimed_level: int | None = Field(ge=0, le=5)


class ClaimedSkillsRequest(BaseModel):
    skills: list[ClaimedSkillUpdate] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def skill_ids_must_be_unique(self) -> ClaimedSkillsRequest:
        skill_ids = [item.skill_id for item in self.skills]
        if len(skill_ids) != len(set(skill_ids)):
            raise ValueError("A skill may only appear once in a claim update.")
        return self


def _repository(
    session: Annotated[AsyncSession, Depends(get_user_session)],
) -> EvidenceRepository:
    return EvidenceRepository(session)


@router.get("/skills", response_model=list[SkillOut])
async def list_skills(
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    return await repository.list_skills()


@router.get("/me/skills", response_model=list[UserSkillOut])
async def list_user_skills(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    rows = await repository.list_user_skills(user_id)
    return [
        {
            **row,
            "demonstrated": row["proficiency"],
            "evidence_basis": "measured" if row["evidence_count"] else "insufficient_evidence",
        }
        for row in rows
    ]


@router.put("/me/skills/claimed", response_model=list[UserSkillOut])
async def update_claimed_skills(
    request: ClaimedSkillsRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    known_skill_ids = {row["id"] for row in await repository.list_skills()}
    missing_skill_ids = [
        str(item.skill_id)
        for item in request.skills
        if item.skill_id not in known_skill_ids
    ]
    if missing_skill_ids:
        raise APIError(
            status_code=422,
            code="unknown_skill",
            message="One or more skill identifiers are not in the active taxonomy.",
            details={"skill_ids": missing_skill_ids},
        )

    await repository.set_claimed_skills(
        user_id,
        [(item.skill_id, item.claimed_level) for item in request.skills],
    )
    rows = await repository.list_user_skills(user_id)
    return [
        {
            **row,
            "demonstrated": row["proficiency"],
            "evidence_basis": "measured" if row["evidence_count"] else "insufficient_evidence",
        }
        for row in rows
    ]


@router.get("/me/skills/{skill_id}/evidence", response_model=list[EvidenceOut])
async def list_skill_evidence(
    skill_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    known_skill_ids = {row["id"] for row in await repository.list_skills()}
    if skill_id not in known_skill_ids:
        raise APIError(
            status_code=404,
            code="skill_not_found",
            message="The requested skill does not exist.",
        )
    return await repository.list_skill_evidence(user_id, skill_id)
