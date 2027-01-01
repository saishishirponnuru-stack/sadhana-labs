from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.api import leetcode as leetcode_api
from app.core.config import Settings
from app.core.security import get_current_user_id
from app.domain.leetcode import AcceptedSubmission, DailyChallenge
from app.main import app

USER_ID = UUID("00000000-0000-4000-8000-000000000001")
JOB_ID = UUID("00000000-0000-4000-8000-000000000099")


class FakeLeetCodeRepository:
    def __init__(self) -> None:
        self.username: str | None = None
        self.enabled = False
        self.sync_enqueued = False
        self.rate_limited = False
        self.fail_code: str | None = None
        self.completed: list[AcceptedSubmission] = []
        self.records: dict[str, AcceptedSubmission] = {}
        self.origins: list[str] = []

    async def connect(self, user_id: UUID, username: str, *, enabled: bool) -> dict[str, Any]:
        assert user_id == USER_ID
        self.username = username
        self.enabled = enabled
        return {}

    async def account_status(self, user_id: UUID) -> dict[str, Any]:
        return {
            "connected": self.username is not None,
            "username": self.username,
            "sync_status": (
                ("stale" if self.enabled else "degraded")
                if self.username
                else "disconnected"
            ),
            "last_synced_at": None,
            "streak": 0,
            "streak_timezone": "Asia/Kolkata",
            "latest_job": None,
        }

    async def enqueue_sync(self, user_id: UUID) -> UUID:
        if self.rate_limited:
            raise TimeoutError("A sync was attempted recently. Wait before trying again.")
        self.sync_enqueued = True
        return JOB_ID

    async def get_sync_job(self, user_id: UUID, job_id: UUID) -> dict[str, Any] | None:
        return None

    async def claim_sync_job(self, user_id: UUID, job_id: UUID) -> str | None:
        return self.username

    async def fail_sync(self, user_id: UUID, job_id: UUID, error_code: str) -> None:
        self.fail_code = error_code

    async def complete_sync(
        self,
        user_id: UUID,
        job_id: UUID,
        submissions: list[AcceptedSubmission],
    ) -> dict[str, int]:
        self.completed.extend(submissions)
        return {
            "received": len(submissions),
            "inserted": len(submissions),
            "evidence_created": len(submissions),
        }

    async def save_daily_challenge(self, user_id: UUID, challenge: DailyChallenge) -> None:
        return None

    async def get_activity(self, user_id: UUID) -> tuple[str, set[date]]:
        return "Asia/Kolkata", set()

    async def daily_completion(
        self,
        user_id: UUID,
        challenge: DailyChallenge,
        timezone: str,
    ) -> str | None:
        return None

    async def get_cached_daily_challenge(self, user_id: UUID) -> DailyChallenge | None:
        return None

    async def record_submission(
        self,
        user_id: UUID,
        submission: AcceptedSubmission,
        *,
        origin: str,
    ) -> tuple[bool, bool]:
        if submission.submission_id in self.records:
            return False, False
        self.records[submission.submission_id] = submission
        self.origins.append(origin)
        return True, True

    async def list_submissions(self, user_id: UUID) -> list[dict[str, Any]]:
        return [
            {
                **submission.model_dump(),
                "origin": self.origins[index],
            }
            for index, submission in enumerate(self.records.values())
        ]

    async def disconnect(self, user_id: UUID) -> bool:
        self.username = None
        return True


class FakeProvider:
    async def recent_accepted(
        self,
        username: str,
        *,
        limit: int = 50,
    ) -> list[AcceptedSubmission]:
        return [
            AcceptedSubmission(
                submission_id="submission-1",
                title_slug="two-sum",
                title="Two Sum",
                difficulty="easy",
                accepted_at=datetime.now(UTC) - timedelta(days=1),
            )
        ]

    async def daily_challenge(self) -> DailyChallenge:
        return DailyChallenge(
            challenge_date=date(2027, 1, 1),
            title_slug="two-sum",
            title="Two Sum",
            difficulty="easy",
            link="https://leetcode.com/problems/two-sum/",
        )


def _client(
    repository: FakeLeetCodeRepository,
    *,
    enabled: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> TestClient:
    monkeypatch.setattr(leetcode_api, "get_settings", lambda: Settings(leetcode_enabled=enabled))
    app.dependency_overrides[leetcode_api._repository] = lambda: repository
    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    return TestClient(app)


def test_connect_validates_username_and_sync_is_disabled_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeLeetCodeRepository()
    try:
        with _client(repository, enabled=False, monkeypatch=monkeypatch) as client:
            invalid = client.post("/api/v1/leetcode/connect", json={"username": "https://x.invalid"})
            connected = client.post("/api/v1/leetcode/connect", json={"username": "practice_user"})
            sync = client.post("/api/v1/leetcode/sync")
            daily = client.get("/api/v1/leetcode/daily")

        assert invalid.status_code == 422
        assert connected.status_code == 200
        assert connected.json()["sync_status"] == "degraded"
        assert connected.json()["public_sync_enabled"] is False
        assert sync.status_code == 503
        assert repository.sync_enqueued is False
        assert daily.json()["state"] == "disabled"
    finally:
        app.dependency_overrides.clear()


def test_import_is_explicit_self_reported_and_idempotent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeLeetCodeRepository()
    accepted_at = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    content = (
        '[{"submission_id":"123","title_slug":"two-sum","title":"Two Sum",'
        f'"difficulty":"easy","accepted_at":"{accepted_at}",'
        '"confirmed":true}]'
    )
    try:
        with _client(repository, enabled=False, monkeypatch=monkeypatch) as client:
            missing_confirmation = client.post(
                "/api/v1/leetcode/import",
                json={
                    "format": "json",
                    "content": content.replace('"confirmed":true', '"confirmed":false'),
                },
            )
            imported = client.post(
                "/api/v1/leetcode/import",
                json={"format": "json", "content": content},
            )
            duplicate = client.post(
                "/api/v1/leetcode/import",
                json={"format": "json", "content": content},
            )

        assert missing_confirmation.status_code == 422
        assert imported.status_code == 200
        assert imported.json()["evidence_label"] == "self-reported"
        assert imported.json()["evidence_created"] == 1
        assert duplicate.json()["duplicates"] == 1
        assert duplicate.json()["evidence_created"] == 0
        assert repository.origins == ["import"]
    finally:
        app.dependency_overrides.clear()


def test_sync_endpoint_queues_background_job_without_accepting_user_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeLeetCodeRepository()
    repository.username = "practice_user"
    scheduled: list[tuple[UUID, UUID]] = []
    session_committed = False

    @asynccontextmanager
    async def fake_session() -> AsyncIterator[object]:
        nonlocal session_committed
        yield object()
        session_committed = True

    async def scheduled_job(user_id: UUID, job_id: UUID) -> None:
        assert session_committed
        scheduled.append((user_id, job_id))

    monkeypatch.setattr(leetcode_api, "process_sync_job", scheduled_job)
    monkeypatch.setattr(leetcode_api, "internal_session", fake_session)
    monkeypatch.setattr(leetcode_api, "LeetCodeRepository", lambda _: repository)
    try:
        with _client(repository, enabled=True, monkeypatch=monkeypatch) as client:
            response = client.post(
                "/api/v1/leetcode/sync",
                json={"user_id": "00000000-0000-4000-8000-000000000099"},
            )

        assert response.status_code == 202
        assert scheduled == [(USER_ID, JOB_ID)]
    finally:
        app.dependency_overrides.clear()


def test_sync_endpoint_enforces_per_user_cooldown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeLeetCodeRepository()
    repository.username = "practice_user"
    repository.rate_limited = True

    @asynccontextmanager
    async def fake_session() -> AsyncIterator[object]:
        yield object()

    monkeypatch.setattr(leetcode_api, "internal_session", fake_session)
    monkeypatch.setattr(leetcode_api, "LeetCodeRepository", lambda _: repository)
    try:
        with _client(repository, enabled=True, monkeypatch=monkeypatch) as client:
            response = client.post("/api/v1/leetcode/sync")

        assert response.status_code == 429
        assert response.json()["code"] == "leetcode_sync_rate_limited"
        assert repository.sync_enqueued is False
    finally:
        app.dependency_overrides.clear()


def test_provider_failure_marks_job_degraded_without_creating_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        repository = FakeLeetCodeRepository()
        repository.username = "practice_user"

        @asynccontextmanager
        async def fake_session() -> AsyncIterator[object]:
            yield object()

        class FailedProvider:
            async def recent_accepted(self, username: str) -> list[AcceptedSubmission]:
                raise leetcode_api.LeetCodeProviderError(
                    "provider_timeout",
                    "not available",
                    504,
                )

        monkeypatch.setattr(leetcode_api, "internal_session", fake_session)
        monkeypatch.setattr(
            leetcode_api,
            "get_settings",
            lambda: Settings(leetcode_enabled=True),
        )
        monkeypatch.setattr(leetcode_api, "LeetCodeRepository", lambda _: repository)
        monkeypatch.setattr(leetcode_api, "LeetCodePublicProvider", FailedProvider)

        await leetcode_api.process_sync_job(USER_ID, JOB_ID)

        assert repository.fail_code == "provider_timeout"
        assert repository.completed == []
        assert repository.records == {}

    asyncio.run(run())


def test_sync_success_records_only_provider_returned_accepted_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        repository = FakeLeetCodeRepository()
        repository.username = "practice_user"
        provider = FakeProvider()
        provider_calls = 0

        @asynccontextmanager
        async def fake_session() -> AsyncIterator[object]:
            yield object()

        class CountingProvider:
            async def recent_accepted(self, username: str) -> list[AcceptedSubmission]:
                nonlocal provider_calls
                provider_calls += 1
                return await provider.recent_accepted(username)

        monkeypatch.setattr(leetcode_api, "internal_session", fake_session)
        monkeypatch.setattr(
            leetcode_api,
            "get_settings",
            lambda: Settings(leetcode_enabled=True),
        )
        monkeypatch.setattr(leetcode_api, "LeetCodeRepository", lambda _: repository)
        monkeypatch.setattr(leetcode_api, "LeetCodePublicProvider", CountingProvider)

        await leetcode_api.process_sync_job(USER_ID, JOB_ID)

        assert provider_calls == 1
        assert [item.submission_id for item in repository.completed] == ["submission-1"]

    asyncio.run(run())


def test_daily_confirmation_is_recorded_as_lower_weight_manual_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeLeetCodeRepository()
    monkeypatch.setattr(leetcode_api, "LeetCodePublicProvider", FakeProvider)
    try:
        with _client(repository, enabled=True, monkeypatch=monkeypatch) as client:
            response = client.post("/api/v1/leetcode/daily/confirm", json={"confirmed": True})

        assert response.status_code == 200
        assert response.json()["evidence_label"] == "self-reported"
        assert repository.origins == ["manual"]
    finally:
        app.dependency_overrides.clear()
