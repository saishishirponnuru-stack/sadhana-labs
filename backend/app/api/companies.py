from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.errors import APIError
from app.core.security import get_current_user_id
from app.domain.companies import (
    CompanyRecord,
    GapItem,
    compute_gap_report,
    extract_skills_with_quotes,
    validate_public_url,
)
from app.domain.notifications import NotificationRecord

router = APIRouter(tags=["companies", "notifications"])

_COMPANIES: dict[str, CompanyRecord] = {}
_NOTIFICATIONS: dict[str, NotificationRecord] = {}


class CreateCompanyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    role_title: str = Field(min_length=1, max_length=160)
    jd_text: str = Field(min_length=1, max_length=20000)
    source_url: str | None = None
    deadline: datetime | None = None


class UpdateCompanyRequest(BaseModel):
    name: str | None = None
    role_title: str | None = None
    deadline: datetime | None = None


@router.post("/companies", response_model=CompanyRecord)
async def create_company(
    payload: CreateCompanyRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> CompanyRecord:
    if payload.source_url:
        try:
            validate_public_url(payload.source_url)
        except ValueError as exc:
            raise APIError(status_code=400, code="ssrf_blocked", message=str(exc)) from exc
    record = CompanyRecord(
        user_id=str(current_user_id),
        name=payload.name,
        role_title=payload.role_title,
        jd_text=payload.jd_text,
        source_url=payload.source_url,
        deadline=payload.deadline,
        extracted_skills=extract_skills_with_quotes(payload.jd_text),
    )
    _COMPANIES[record.id] = record
    return record


@router.get("/companies/{company_id}/gap", response_model=list[GapItem])
async def get_company_gap(
    company_id: str,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> list[GapItem]:
    record = _COMPANIES.get(company_id)
    if record is None or record.user_id != str(current_user_id):
        raise APIError(status_code=404, code="company_not_found", message="Company not found.")
    # Empty demonstrated_scores here until wired to live evidence query; never fabricate scores.
    return compute_gap_report(record, {})


@router.patch("/companies/{company_id}", response_model=CompanyRecord)
async def update_company(
    company_id: str,
    payload: UpdateCompanyRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> CompanyRecord:
    record = _COMPANIES.get(company_id)
    if record is None or record.user_id != str(current_user_id):
        raise APIError(status_code=404, code="company_not_found", message="Company not found.")
    if payload.name is not None:
        record.name = payload.name
    if payload.role_title is not None:
        record.role_title = payload.role_title
    if payload.deadline is not None:
        record.deadline = payload.deadline
    return record


@router.delete("/companies/{company_id}")
async def delete_company(
    company_id: str,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> dict[str, str]:
    record = _COMPANIES.get(company_id)
    if record is None or record.user_id != str(current_user_id):
        raise APIError(status_code=404, code="company_not_found", message="Company not found.")
    del _COMPANIES[company_id]
    return {"status": "deleted", "id": company_id}


@router.get("/notifications", response_model=list[NotificationRecord])
async def list_notifications(
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> list[NotificationRecord]:
    return [n for n in _NOTIFICATIONS.values() if n.user_id == str(current_user_id)]


@router.patch("/notifications/{notification_id}/read", response_model=NotificationRecord)
async def mark_notification_read(
    notification_id: str,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> NotificationRecord:
    record = _NOTIFICATIONS.get(notification_id)
    if record is None or record.user_id != str(current_user_id):
        raise APIError(status_code=404, code="notification_not_found", message="Not found.")
    record.read_at = datetime.now(UTC)
    return record
