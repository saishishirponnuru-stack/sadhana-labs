from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.core.security import get_current_user_id
from app.db.repository import EvidenceRepository
from app.db.session import get_user_session

router = APIRouter(prefix="/api/v1", tags=["profile"])


class ProfileSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    daily_budget_minutes: int = Field(default=120, ge=15, le=480)
    reminders_enabled: bool | None = None


class ProfileOut(BaseModel):
    user_id: UUID
    display_name: str | None
    timezone: str
    target_graduation_year: int | None
    onboarding_step: str
    settings: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=120)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    target_graduation_year: int | None = Field(default=None, ge=2020, le=2100)
    settings: ProfileSettings | None = None

    @field_validator("settings")
    @classmethod
    def settings_must_not_be_null(
        cls, value: ProfileSettings | None
    ) -> ProfileSettings:
        if value is None:
            raise ValueError("settings cannot be null")
        return value

    @field_validator("timezone")
    @classmethod
    def timezone_must_exist(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("timezone cannot be null")
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as error:
            raise ValueError("timezone must be a recognized IANA timezone") from error
        return value


class OnboardingStepRequest(BaseModel):
    step: Literal[
        "welcome",
        "target_roles",
        "claimed_skills",
        "leetcode",
        "github",
        "preferences",
        "complete",
    ]


class TargetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    deadline: date | None = None
    priority: int = Field(default=0, ge=0, le=5)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        title = value.strip()
        if not title:
            raise ValueError("title cannot be blank")
        return title


class TargetPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    deadline: date | None = None
    priority: int | None = Field(default=None, ge=0, le=5)
    status: Literal["interested", "preparing", "applied", "closed"] | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("title cannot be null")
        title = value.strip()
        if not title:
            raise ValueError("title cannot be blank")
        return title

    @field_validator("priority")
    @classmethod
    def priority_must_not_be_null(cls, value: int | None) -> int:
        if value is None:
            raise ValueError("priority cannot be null")
        return value

    @field_validator("status")
    @classmethod
    def status_must_not_be_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("status cannot be null")
        return value


class TargetOut(BaseModel):
    id: UUID
    title: str
    company: str | None
    deadline: date | None
    priority: int
    status: str
    created_at: datetime
    updated_at: datetime


def _repository(
    session: Annotated[AsyncSession, Depends(get_user_session)],
) -> EvidenceRepository:
    return EvidenceRepository(session)


@router.get("/me", response_model=ProfileOut)
async def get_profile(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> dict[str, Any]:
    profile = await repository.get_profile(user_id)
    if profile is None:
        raise RuntimeError("The authenticated profile could not be initialized.")
    return profile


@router.patch("/me", response_model=ProfileOut)
async def update_profile(
    request: ProfilePatch,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> dict[str, Any]:
    updates = request.model_dump(exclude_unset=True)
    profile = await repository.update_profile(user_id, updates)
    if profile is None:
        raise RuntimeError("The authenticated profile could not be initialized.")
    return profile


@router.post("/me/onboarding/step", response_model=ProfileOut)
async def update_onboarding_step(
    request: OnboardingStepRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> dict[str, Any]:
    profile = await repository.update_onboarding_step(user_id, request.step)
    if profile is None:
        raise RuntimeError("The authenticated profile could not be initialized.")
    return profile


@router.get("/me/targets", response_model=list[TargetOut])
async def list_targets(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    return await repository.list_targets(user_id)


@router.post(
    "/me/targets",
    response_model=TargetOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_target(
    request: TargetCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> dict[str, Any]:
    target = await repository.create_target(user_id, request.model_dump())
    if target is None:
        raise RuntimeError("The target role was not available after creation.")
    return target


@router.patch("/me/targets/{target_id}", response_model=TargetOut)
async def update_target(
    target_id: UUID,
    request: TargetPatch,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> dict[str, Any]:
    target = await repository.update_target(
        user_id,
        target_id,
        request.model_dump(exclude_unset=True),
    )
    if target is None:
        raise APIError(
            status_code=404,
            code="target_not_found",
            message="The requested target role does not exist.",
        )
    return target


@router.delete("/me/targets/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_target(
    target_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[EvidenceRepository, Depends(_repository)],
) -> Response:
    deleted = await repository.delete_target(user_id, target_id)
    if not deleted:
        raise APIError(
            status_code=404,
            code="target_not_found",
            message="The requested target role does not exist.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
