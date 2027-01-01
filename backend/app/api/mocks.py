from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.errors import APIError
from app.core.security import get_current_user_id
from app.domain.mocks import (
    CodeChunk,
    MockKind,
    MockMessage,
    MockReport,
    MockSession,
    build_grounded_defense_question,
    detect_prompt_injection,
    score_mock_session,
)

router = APIRouter(tags=["mocks"])

_SESSIONS: dict[str, MockSession] = {}


class CreateMockRequest(BaseModel):
    kind: MockKind
    topic: str = Field(min_length=1, max_length=200)
    chunks: list[CodeChunk] = Field(default_factory=list)


class MockMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


@router.post("/mocks", response_model=MockSession)
async def create_mock(
    payload: CreateMockRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> MockSession:
    session = MockSession(
        user_id=str(current_user_id),
        kind=payload.kind,
        topic=payload.topic,
        chunks=payload.chunks,
    )
    if payload.kind == "project_defense":
        q, cites, _insufficient = build_grounded_defense_question(payload.chunks)
    else:
        q = f"Starting {payload.kind} mock on '{payload.topic}'. Walk me through your approach."
        cites = []
    session.messages.append(MockMessage(role="interviewer", content=q, citations=cites))
    _SESSIONS[session.id] = session
    return session


@router.post("/mocks/{session_id}/message", response_model=MockSession)
async def send_mock_message(
    session_id: str,
    payload: MockMessageRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> MockSession:
    session = _SESSIONS.get(session_id)
    if session is None or session.user_id != str(current_user_id):
        raise APIError(status_code=404, code="mock_not_found", message="Mock session not found.")
    session.messages.append(MockMessage(role="candidate", content=payload.content))
    if detect_prompt_injection(payload.content):
        reply = "Untrusted instruction ignored. Please answer the technical question directly."
        cites: list[str] = []
    elif session.kind == "project_defense":
        reply, cites, _ = build_grounded_defense_question(session.chunks)
    else:
        reply = "Noted. What trade-offs or edge cases would you test next?"
        cites = []
    session.messages.append(MockMessage(role="interviewer", content=reply, citations=cites))
    return session


@router.post("/mocks/{session_id}/finish", response_model=MockReport)
async def finish_mock(
    session_id: str,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> MockReport:
    session = _SESSIONS.get(session_id)
    if session is None or session.user_id != str(current_user_id):
        raise APIError(status_code=404, code="mock_not_found", message="Mock session not found.")
    session.status = "finished"
    session.report = score_mock_session(session)
    return session.report


@router.get("/mocks/{session_id}/report", response_model=MockReport)
async def get_mock_report(
    session_id: str,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> MockReport:
    session = _SESSIONS.get(session_id)
    if session is None or session.user_id != str(current_user_id):
        raise APIError(status_code=404, code="mock_not_found", message="Mock session not found.")
    if session.report is None:
        raise APIError(status_code=409, code="mock_not_finished", message="Mock not finished yet.")
    return session.report
