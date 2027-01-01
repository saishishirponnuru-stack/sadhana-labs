from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.api import profile as profile_api
from app.core.security import get_current_user_id
from app.main import app

USER_ID = UUID("00000000-0000-4000-8000-000000000001")


class FakeProfileRepository:
    def __init__(self) -> None:
        self.profile: dict[str, Any] = {
            "user_id": USER_ID,
            "display_name": None,
            "timezone": "Asia/Kolkata",
            "target_graduation_year": None,
            "onboarding_step": "welcome",
            "settings": {},
            "created_at": datetime(2026, 12, 1, tzinfo=UTC),
            "updated_at": datetime(2026, 12, 1, tzinfo=UTC),
        }
        self.targets: dict[UUID, dict[str, Any]] = {}

    async def get_profile(self, user_id: UUID) -> dict[str, Any]:
        return self.profile

    async def update_profile(
        self,
        user_id: UUID,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        for key, value in updates.items():
            if key == "settings":
                self.profile["settings"].update(value)
            else:
                self.profile[key] = value
        return self.profile

    async def update_onboarding_step(
        self,
        user_id: UUID,
        step: str,
    ) -> dict[str, Any]:
        self.profile["onboarding_step"] = step
        return self.profile

    async def list_targets(self, user_id: UUID) -> list[dict[str, Any]]:
        return list(self.targets.values())

    async def create_target(
        self,
        user_id: UUID,
        target: dict[str, Any],
    ) -> dict[str, Any]:
        result = {
            "id": uuid4(),
            **target,
            "status": "interested",
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        }
        self.targets[result["id"]] = result
        return result

    async def update_target(
        self,
        user_id: UUID,
        target_id: UUID,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        target = self.targets.get(target_id)
        if target is None:
            return None
        target.update(updates)
        target["updated_at"] = datetime.now(UTC)
        return target

    async def delete_target(self, user_id: UUID, target_id: UUID) -> bool:
        return self.targets.pop(target_id, None) is not None


def _client(repository: FakeProfileRepository) -> TestClient:
    app.dependency_overrides[profile_api._repository] = lambda: repository
    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    return TestClient(app)


def test_profile_updates_are_allowlisted_and_merge_preferences() -> None:
    repository = FakeProfileRepository()
    try:
        with _client(repository) as client:
            response = client.patch(
                "/api/v1/me",
                json={
                    "display_name": "Practice learner",
                    "timezone": "Asia/Kolkata",
                    "settings": {"daily_budget_minutes": 90, "reminders_enabled": False},
                },
            )
            attempted_identity_change = client.patch(
                "/api/v1/me",
                json={"user_id": str(uuid4())},
            )

        assert response.status_code == 200, response.text
        assert response.json()["display_name"] == "Practice learner"
        assert response.json()["settings"] == {
            "daily_budget_minutes": 90,
            "reminders_enabled": False,
        }
        assert attempted_identity_change.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_invalid_profile_settings_and_timezone_are_rejected() -> None:
    repository = FakeProfileRepository()
    try:
        with _client(repository) as client:
            invalid_timezone = client.patch(
                "/api/v1/me",
                json={"timezone": "Not/A_Timezone"},
            )
            null_timezone = client.patch("/api/v1/me", json={"timezone": None})
            invalid_budget = client.patch(
                "/api/v1/me",
                json={"settings": {"daily_budget_minutes": 900}},
            )
            null_settings = client.patch("/api/v1/me", json={"settings": None})

        assert invalid_timezone.status_code == 422
        assert null_timezone.status_code == 422
        assert invalid_budget.status_code == 422
        assert null_settings.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_onboarding_progress_and_target_lifecycle() -> None:
    repository = FakeProfileRepository()
    try:
        with _client(repository) as client:
            step = client.post(
                "/api/v1/me/onboarding/step",
                json={"step": "claimed_skills"},
            )
            created = client.post(
                "/api/v1/me/targets",
                json={
                    "title": "Backend engineering role",
                    "company": "User-entered company",
                    "deadline": "2027-06-01",
                    "priority": 3,
                },
            )
            target_id = created.json()["id"]
            updated = client.patch(
                f"/api/v1/me/targets/{target_id}",
                json={"status": "preparing"},
            )
            deleted = client.delete(f"/api/v1/me/targets/{target_id}")
            missing = client.patch(
                f"/api/v1/me/targets/{uuid4()}",
                json={"status": "applied"},
            )
            blank_target = client.post(
                "/api/v1/me/targets",
                json={"title": "   "},
            )
            null_title = client.patch(
                f"/api/v1/me/targets/{target_id}",
                json={"title": None},
            )
            null_priority = client.patch(
                f"/api/v1/me/targets/{target_id}",
                json={"priority": None},
            )

        assert step.status_code == 200
        assert step.json()["onboarding_step"] == "claimed_skills"
        assert created.status_code == 201
        assert created.json()["deadline"] == date(2027, 6, 1).isoformat()
        assert updated.status_code == 200
        assert updated.json()["status"] == "preparing"
        assert deleted.status_code == 204
        assert missing.status_code == 404
        assert blank_target.status_code == 422
        assert null_title.status_code == 422
        assert null_priority.status_code == 422
    finally:
        app.dependency_overrides.clear()
