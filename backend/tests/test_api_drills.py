from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.api import drills as drills_api
from app.core.security import get_current_user_id
from app.domain.drill import CaseResult, SandboxResult
from app.domain.drill import TestCase as DrillTestCase
from app.main import app
from app.providers.sandbox import SandboxProviderError

USER_ID = UUID("00000000-0000-4000-8000-000000000001")
ATTEMPT_ID = UUID("00000000-0000-4000-8000-000000000011")
PROBLEM_ID = UUID("00000000-0000-4000-8000-000000000012")


class FakeRepository:
    def __init__(self) -> None:
        self.finish_calls: list[bool] = []
        self.failure_codes: list[str] = []

    async def list_problems(self) -> list[dict[str, Any]]:
        return [{"slug": "sample", "title": "Sample", "difficulty": "easy", "tags": ["arrays"]}]

    async def get_problem(self, slug: str) -> dict[str, Any] | None:
        return {
            "id": PROBLEM_ID,
            "slug": slug,
            "title": "Sample",
            "difficulty": "easy",
            "tags": ["arrays"],
            "prompt_md": "Solve the sample problem.",
            "starter_code": {"python": "def solve(data):\n    return None"},
            "visible_tests": [{"input": 1, "expected": 1}],
        }

    async def start_attempt(self, user_id: UUID, slug: str) -> dict[str, Any] | None:
        return {
            "id": ATTEMPT_ID,
            "code": "def solve(data):\n    return None",
            "hints_used": 0,
            "solution_viewed": False,
        }

    async def reserve_execution(self, **kwargs: Any) -> dict[str, Any]:
        return {
            "cached": False,
            "attempt_id": ATTEMPT_ID,
            "difficulty": "easy",
            "tags": ["arrays"],
            "hints_used": 0,
            "solution_viewed": False,
            "problem_id": PROBLEM_ID,
            "tests": {
                "visible": [{"input": 1, "expected": 1}],
                "hidden": [{"input": 2, "expected": 2}],
            },
        }

    async def finish_execution(
        self,
        *,
        user_id: UUID,
        attempt_id: UUID,
        verdict: SandboxResult,
        judged: bool,
    ) -> list[str]:
        self.finish_calls.append(judged)
        return ["dsa-problem-solving"] if judged and verdict.passed else []

    async def fail_execution(self, user_id: UUID, attempt_id: UUID, code: str) -> None:
        self.failure_codes.append(code)

    async def reveal_hint(self, **kwargs: Any) -> dict[str, Any]:
        return {"index": 1, "hint": "Track the current value."}

    async def reveal_solution(self, **kwargs: Any) -> str:
        return "A single pass is sufficient."


class PassingProvider:
    def __init__(self) -> None:
        self.cases: list[DrillTestCase] = []
        self.include_details = False

    async def run(
        self,
        code: str,
        cases: list[DrillTestCase],
        *,
        include_details: bool,
    ) -> SandboxResult:
        self.cases = cases
        self.include_details = include_details
        return SandboxResult(
            status="passed",
            passed=True,
            passed_count=len(cases),
            total=len(cases),
            output="",
            cases=(
                [CaseResult(passed=True, actual=repr(case.expected)) for case in cases]
                if include_details
                else []
            ),
            duration_ms=10,
        )


class FailingProvider:
    async def run(
        self,
        code: str,
        cases: list[DrillTestCase],
        *,
        include_details: bool,
    ) -> SandboxResult:
        raise SandboxProviderError(
            "sandbox_provider_unavailable",
            "Sandbox unavailable.",
        )


@asynccontextmanager
async def _fake_internal_session() -> AsyncIterator[object]:
    yield object()


def _client(
    repository: FakeRepository,
    monkeypatch: pytest.MonkeyPatch,
    provider: object | None = None,
) -> TestClient:
    app.dependency_overrides[drills_api._repository] = lambda: repository
    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    monkeypatch.setattr(drills_api, "internal_session", _fake_internal_session)
    monkeypatch.setattr(drills_api, "DrillRepository", lambda _: repository)
    if provider is not None:
        monkeypatch.setattr(drills_api, "create_sandbox_provider", lambda _: provider)
    return TestClient(app)


def test_problem_detail_does_not_expose_hidden_tests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    try:
        with _client(repository, monkeypatch) as client:
            response = client.get("/api/v1/drills/sample")
        assert response.status_code == 200
        body = response.json()
        assert body["visible_tests"] == [{"input": 1, "expected": 1}]
        assert "hidden" not in body
        assert "tests" not in body
    finally:
        app.dependency_overrides.clear()


def test_visible_run_never_creates_skill_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    provider = PassingProvider()
    try:
        with _client(repository, monkeypatch, provider) as client:
            response = client.post(
                "/api/v1/drills/sample/run",
                json={"attempt_id": str(ATTEMPT_ID), "code": "def solve(data): return data"},
            )
        assert response.status_code == 200
        assert response.json()["passed"]
        assert response.json()["judged"] is False
        assert response.json()["evidence_created"] is False
        assert len(provider.cases) == 1
        assert provider.include_details
        assert repository.finish_calls == [False]
    finally:
        app.dependency_overrides.clear()


def test_judged_pass_runs_hidden_cases_and_creates_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    provider = PassingProvider()
    try:
        with _client(repository, monkeypatch, provider) as client:
            response = client.post(
                "/api/v1/drills/sample/submit",
                headers={"Idempotency-Key": "attempt-submit-1"},
                json={
                    "attempt_id": str(ATTEMPT_ID),
                    "code": "def solve(data): return data",
                    "timed": True,
                    "complexity_claim": "O(1)",
                    "explanation": "Returns the supplied value.",
                },
            )
        assert response.status_code == 200
        assert response.json()["judged"] is True
        assert response.json()["evidence_created"] is True
        assert response.json()["evidence_skills"] == ["dsa-problem-solving"]
        assert len(provider.cases) == 2
        assert provider.include_details is False
        assert repository.finish_calls == [True]
    finally:
        app.dependency_overrides.clear()


def test_provider_failure_marks_attempt_without_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    try:
        with _client(repository, monkeypatch, FailingProvider()) as client:
            response = client.post(
                "/api/v1/drills/sample/submit",
                headers={"Idempotency-Key": "attempt-submit-failure"},
                json={
                    "attempt_id": str(ATTEMPT_ID),
                    "code": "def solve(data): return data",
                },
            )
        assert response.status_code == 503
        assert repository.failure_codes == ["sandbox_provider_unavailable"]
        assert repository.finish_calls == []
    finally:
        app.dependency_overrides.clear()


def test_hints_and_solution_have_explicit_attempt_scoped_responses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    try:
        with _client(repository, monkeypatch) as client:
            hint = client.post(
                "/api/v1/drills/sample/hint",
                json={"attempt_id": str(ATTEMPT_ID)},
            )
            solution = client.post(
                "/api/v1/drills/sample/solution",
                json={"attempt_id": str(ATTEMPT_ID)},
            )
        assert hint.status_code == 200
        assert hint.json()["index"] == 1
        assert solution.status_code == 200
        assert "reduces later drill evidence weight" in solution.json()["integrity_note"]
    finally:
        app.dependency_overrides.clear()
