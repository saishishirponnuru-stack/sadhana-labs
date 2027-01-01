from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.api import plans as plans_api
from app.core.security import get_current_user_id
from app.domain.planner import DailyPlan
from app.main import app

USER_ID = UUID("00000000-0000-4000-8000-000000000001")
CARD_ID = UUID("00000000-0000-4000-8000-000000000020")


class FakePlanRepository:
    def __init__(self) -> None:
        self.saved_plan: DailyPlan | None = None
        self.plan_id = uuid4()
        self.due_revisions: list[dict[str, Any]] = []
        self.frontier_drill: dict[str, Any] | None = None
        self.update_result: tuple[dict[str, Any] | None, bool] = (None, False)

    async def get_daily_plan(
        self,
        user_id: UUID,
        plan_date: date,
    ) -> dict[str, Any] | None:
        if self.saved_plan is None:
            return None
        return {
            "id": self.plan_id,
            "plan_date": plan_date,
            "generated_by": "deterministic",
            "rationale": f"Deterministic plan; {self.saved_plan.total_minutes} minutes scheduled.",
            "status": "active",
            "created_at": datetime.now(UTC),
            "items": [
                {
                    "id": uuid4(),
                    "kind": item.candidate.kind,
                    "ref_id": CARD_ID,
                    "title": item.candidate.title,
                    "est_minutes": item.candidate.est_minutes,
                    "priority_score": item.priority_score,
                    "rationale": item.rationale,
                    "status": "pending",
                    "completed_at": None,
                }
                for item in self.saved_plan.items
            ],
        }

    async def list_due_revisions(self, user_id: UUID) -> list[dict[str, Any]]:
        return self.due_revisions

    async def get_frontier_drill(self, user_id: UUID) -> dict[str, Any] | None:
        return self.frontier_drill

    async def save_daily_plan(
        self,
        user_id: UUID,
        plan_date: date,
        plan: DailyPlan,
    ) -> UUID:
        self.saved_plan = plan
        return self.plan_id

    async def update_plan_item(
        self,
        user_id: UUID,
        item_id: UUID,
        status: str,
    ) -> tuple[dict[str, Any] | None, bool]:
        return self.update_result


def _client(repository: FakePlanRepository) -> TestClient:
    app.dependency_overrides[plans_api._repository] = lambda: repository
    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    return TestClient(app)


def test_missing_plan_is_an_explicit_empty_state_not_synthetic_work() -> None:
    repository = FakePlanRepository()
    try:
        with _client(repository) as client:
            response = client.get("/api/v1/me/plan/today")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "not_generated"
        assert body["items"] == []
        assert body["total_minutes"] == 0
        assert any("omitted" in notice for notice in body["notices"])
    finally:
        app.dependency_overrides.clear()


def test_regeneration_uses_only_real_due_revision_cards() -> None:
    repository = FakePlanRepository()
    repository.due_revisions = [
        {
            "id": CARD_ID,
            "skill_name": "Arrays and Hashing",
            "problem_title": None,
            "due_at": datetime.now(UTC) - timedelta(minutes=5),
        }
    ]
    repository.frontier_drill = {
        "id": uuid4(),
        "title": "Longest Rising Streak",
        "difficulty": "easy",
    }
    try:
        with _client(repository) as client:
            response = client.post("/api/v1/me/plan/regenerate")

        assert response.status_code == 200
        body = response.json()
        assert len(body["items"]) == 2
        assert body["items"][0]["title"] == "Review Arrays and Hashing"
        assert body["items"][0]["kind"] == "revision"
        assert body["items"][1]["title"] == "Practice Longest Rising Streak"
        assert body["items"][1]["kind"] == "drill"
        assert body["items"][1]["rationale"].startswith("This authored drill")
        assert body["total_minutes"] == 40
    finally:
        app.dependency_overrides.clear()


def test_plan_item_update_returns_not_found_for_other_or_missing_items() -> None:
    repository = FakePlanRepository()
    try:
        with _client(repository) as client:
            response = client.patch(
                f"/api/v1/me/plan/items/{uuid4()}",
                json={"status": "completed"},
            )

        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_plan_item_cannot_be_completed_without_linked_activity() -> None:
    repository = FakePlanRepository()
    item_id = uuid4()
    repository.update_result = (
        {
            "id": item_id,
            "kind": "revision",
            "ref_id": CARD_ID,
            "title": "Review Arrays and Hashing",
            "est_minutes": 15,
            "priority_score": 0.25,
            "rationale": "This card is due for spaced revision.",
            "status": "pending",
            "completed_at": None,
        },
        False,
    )
    try:
        with _client(repository) as client:
            response = client.patch(
                f"/api/v1/me/plan/items/{item_id}",
                json={"status": "completed"},
            )

        assert response.status_code == 409
        assert response.json()["code"] == "activity_incomplete"
    finally:
        app.dependency_overrides.clear()
