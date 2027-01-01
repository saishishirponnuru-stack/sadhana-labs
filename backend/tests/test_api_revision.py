from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.api import revision as revision_api
from app.core.security import get_current_user_id
from app.main import app

USER_ID = UUID("00000000-0000-4000-8000-000000000001")
CARD_ID = UUID("00000000-0000-4000-8000-000000000021")


class FakeRepository:
    def __init__(self) -> None:
        self.reviewed: dict[str, Any] | None = None

    async def list_due_revisions(self, user_id: UUID) -> list[dict[str, Any]]:
        return [
            {
                "id": CARD_ID,
                "problem_id": uuid4(),
                "skill_id": None,
                "due_at": datetime.now(UTC) - timedelta(minutes=1),
                "problem_slug": "sample-problem",
                "problem_title": "Sample Problem",
                "difficulty": "easy",
                "skill_name": None,
            }
        ]

    async def review_revision(
        self,
        *,
        user_id: UUID,
        card_id: UUID,
        rating: str,
    ) -> dict[str, Any] | None:
        if card_id != CARD_ID:
            return None
        self.reviewed = {
            "card_id": card_id,
            "rating": rating,
            "reviewed_at": datetime.now(UTC),
            "due_at": datetime.now(UTC) + timedelta(days=1),
        }
        return self.reviewed


def _client(repository: FakeRepository) -> TestClient:
    app.dependency_overrides[revision_api._repository] = lambda: repository
    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    return TestClient(app)


def test_due_revision_queue_contains_only_repository_returned_cards() -> None:
    repository = FakeRepository()
    try:
        with _client(repository) as client:
            response = client.get("/api/v1/revision/due")
        assert response.status_code == 200
        assert response.json()[0]["problem_title"] == "Sample Problem"
    finally:
        app.dependency_overrides.clear()


def test_review_persists_rating_and_returns_next_due_time() -> None:
    repository = FakeRepository()
    try:
        with _client(repository) as client:
            response = client.post(
                f"/api/v1/revision/{CARD_ID}/review",
                json={"rating": "Good"},
            )
        assert response.status_code == 200
        assert response.json()["rating"] == "Good"
        assert response.json()["due_at"] > response.json()["reviewed_at"]
        assert repository.reviewed is not None
    finally:
        app.dependency_overrides.clear()


def test_review_does_not_disclose_a_card_not_owned_by_the_user() -> None:
    repository = FakeRepository()
    try:
        with _client(repository) as client:
            response = client.post(
                f"/api/v1/revision/{uuid4()}/review",
                json={"rating": "Again"},
            )
        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
