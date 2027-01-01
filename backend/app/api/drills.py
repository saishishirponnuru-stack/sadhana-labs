from __future__ import annotations

from typing import Annotated, Any, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import APIError
from app.core.ratelimit import limiter
from app.core.security import get_current_user_id
from app.db.drill_repository import DrillRepository, DrillRepositoryError
from app.db.session import get_internal_session, internal_session
from app.domain.drill import (
    SandboxResult,
    parse_test_suite,
    request_digest,
    validate_source,
)
from app.providers.sandbox import (
    SandboxProviderError,
    create_sandbox_provider,
)

router = APIRouter(prefix="/api/v1/drills", tags=["drills"])


class ProblemSummary(BaseModel):
    slug: str
    title: str
    difficulty: str
    tags: list[str]


class ProblemDetail(ProblemSummary):
    id: UUID
    prompt_md: str
    starter_code: dict[str, str]
    visible_tests: list[dict[str, Any]]


class AttemptStart(BaseModel):
    attempt_id: UUID
    code: str
    hints_used: int
    solution_viewed: bool


class AttemptRequest(BaseModel):
    attempt_id: UUID
    code: str = Field(max_length=65_536)


class SubmitRequest(AttemptRequest):
    timed: bool = False
    complexity_claim: str | None = Field(default=None, max_length=80)
    explanation: str | None = Field(default=None, max_length=4_000)


class HintRequest(BaseModel):
    attempt_id: UUID


class HintResponse(BaseModel):
    index: int
    hint: str


class SolutionResponse(BaseModel):
    solution_md: str
    integrity_note: str


class ExecutionResponse(BaseModel):
    attempt_id: UUID
    status: str
    judged: bool
    passed: bool
    passed_count: int
    total: int
    output: str
    duration_ms: int
    cases: list[dict[str, Any]]
    evidence_created: bool
    evidence_skills: list[str]


def _repository(
    session: Annotated[AsyncSession, Depends(get_internal_session)],
) -> DrillRepository:
    return DrillRepository(session)


def _raise_repository_error(error: DrillRepositoryError) -> NoReturn:
    raise APIError(error.status_code, error.code, error.message) from error


def _result_response(
    *,
    attempt_id: UUID,
    verdict: SandboxResult,
    judged: bool,
    evidence_skills: list[str],
) -> ExecutionResponse:
    return ExecutionResponse(
        attempt_id=attempt_id,
        status=verdict.status,
        judged=judged,
        passed=verdict.passed,
        passed_count=verdict.passed_count,
        total=verdict.total,
        output=verdict.output,
        duration_ms=verdict.duration_ms,
        cases=[case.model_dump(mode="json") for case in verdict.cases],
        evidence_created=bool(judged and verdict.passed and evidence_skills),
        evidence_skills=evidence_skills,
    )


async def _execute(
    *,
    user_id: UUID,
    slug: str,
    request: SubmitRequest,
    judged: bool,
    idempotency_key: str | None,
) -> ExecutionResponse:
    try:
        validate_source(request.code)
    except ValueError as error:
        raise APIError(422, "invalid_source", str(error)) from error

    try:
        provider = create_sandbox_provider(get_settings())
    except SandboxProviderError as error:
        raise APIError(error.status_code, error.code, error.message) from error

    digest = (
        request_digest(
            problem_id=f"{slug}:{request.attempt_id}",
            code=request.code,
            timed=request.timed if judged else False,
            complexity_claim=request.complexity_claim if judged else None,
            explanation=request.explanation if judged else None,
        )
        if judged
        else None
    )
    try:
        async with internal_session() as session:
            repository = DrillRepository(session)
            reservation = await repository.reserve_execution(
                user_id=user_id,
                attempt_id=request.attempt_id,
                slug=slug,
                code=request.code,
                timed=request.timed if judged else False,
                complexity_claim=request.complexity_claim if judged else None,
                explanation=request.explanation if judged else None,
                idempotency_key=idempotency_key,
                request_hash=digest,
            )
    except DrillRepositoryError as error:
        _raise_repository_error(error)

    if reservation["cached"]:
        stored = reservation["verdict"]
        if reservation["status"] == "error":
            raise APIError(
                503,
                str(stored.get("code", "sandbox_provider_unavailable")),
                "The sandbox could not complete this submission. Start a new attempt to retry.",
            )
        evidence_skills = list(stored.pop("evidence_skills", []))
        verdict = SandboxResult.model_validate(stored)
        return _result_response(
            attempt_id=reservation["attempt_id"],
            verdict=verdict,
            judged=judged,
            evidence_skills=evidence_skills,
        )

    try:
        suite = parse_test_suite(reservation["tests"])
    except ValueError as error:
        async with internal_session() as session:
            await DrillRepository(session).fail_execution(
                user_id,
                request.attempt_id,
                "invalid_problem_metadata",
            )
        raise APIError(
            500,
            "invalid_problem_metadata",
            "The authored problem could not be judged.",
        ) from error

    cases = suite.visible + suite.hidden if judged else suite.visible
    try:
        verdict = await provider.run(
            request.code,
            cases,
            include_details=not judged,
        )
    except SandboxProviderError as error:
        async with internal_session() as session:
            await DrillRepository(session).fail_execution(
                user_id,
                request.attempt_id,
                error.code,
            )
        raise APIError(error.status_code, error.code, error.message) from error
    except ValueError as error:
        async with internal_session() as session:
            await DrillRepository(session).fail_execution(
                user_id,
                request.attempt_id,
                "sandbox_invalid_result",
            )
        raise APIError(
            503,
            "sandbox_invalid_result",
            "The sandbox returned a result that could not be verified.",
        ) from error

    try:
        async with internal_session() as session:
            evidence_skills = await DrillRepository(session).finish_execution(
                user_id=user_id,
                attempt_id=request.attempt_id,
                verdict=verdict,
                judged=judged,
            )
    except DrillRepositoryError as error:
        _raise_repository_error(error)
    return _result_response(
        attempt_id=request.attempt_id,
        verdict=verdict,
        judged=judged,
        evidence_skills=evidence_skills,
    )


@router.get("", response_model=list[ProblemSummary])
async def list_problems(
    repository: Annotated[DrillRepository, Depends(_repository)],
) -> list[dict[str, Any]]:
    return await repository.list_problems()


@router.get("/{slug}", response_model=ProblemDetail)
async def get_problem(
    slug: str,
    repository: Annotated[DrillRepository, Depends(_repository)],
) -> dict[str, Any]:
    problem = await repository.get_problem(slug)
    if problem is None:
        raise APIError(404, "problem_not_found", "The requested authored problem was not found.")
    return problem


@router.post("/{slug}/start", response_model=AttemptStart)
async def start_attempt(
    slug: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[DrillRepository, Depends(_repository)],
) -> dict[str, Any]:
    attempt = await repository.start_attempt(user_id, slug)
    if attempt is None:
        raise APIError(404, "problem_not_found", "The requested authored problem was not found.")
    return {
        "attempt_id": attempt["id"],
        "code": attempt["code"],
        "hints_used": attempt["hints_used"],
        "solution_viewed": attempt["solution_viewed"],
    }


@router.post("/{slug}/run", response_model=ExecutionResponse)
@limiter.limit("5/minute")
async def run_drill(
    request: Request,
    slug: str,
    body: AttemptRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ExecutionResponse:
    return await _execute(
        user_id=user_id,
        slug=slug,
        request=SubmitRequest(attempt_id=body.attempt_id, code=body.code),
        judged=False,
        idempotency_key=None,
    )


@router.post("/{slug}/submit", response_model=ExecutionResponse)
@limiter.limit("5/minute")
async def submit_drill(
    request: Request,
    slug: str,
    body: SubmitRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key", min_length=1, max_length=128),
    ],
) -> ExecutionResponse:
    return await _execute(
        user_id=user_id,
        slug=slug,
        request=body,
        judged=True,
        idempotency_key=idempotency_key,
    )


@router.post("/{slug}/hint", response_model=HintResponse)
async def reveal_hint(
    slug: str,
    body: HintRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[DrillRepository, Depends(_repository)],
) -> dict[str, Any]:
    try:
        hint = await repository.reveal_hint(
            user_id=user_id,
            attempt_id=body.attempt_id,
            slug=slug,
        )
    except DrillRepositoryError as error:
        _raise_repository_error(error)
    if hint is None:
        raise APIError(404, "attempt_not_found", "The drill attempt was not found.")
    return hint


@router.post("/{slug}/solution", response_model=SolutionResponse)
async def reveal_solution(
    slug: str,
    body: HintRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[DrillRepository, Depends(_repository)],
) -> dict[str, str]:
    try:
        solution = await repository.reveal_solution(
            user_id=user_id,
            attempt_id=body.attempt_id,
            slug=slug,
        )
    except DrillRepositoryError as error:
        _raise_repository_error(error)
    if solution is None:
        raise APIError(404, "attempt_not_found", "The drill attempt was not found.")
    return {
        "solution_md": solution,
        "integrity_note": (
            "Viewing the solution is recorded and reduces later drill evidence weight."
        ),
    }
