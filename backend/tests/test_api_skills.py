from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient

from app.api import skills as skills_api
from app.core.security import get_current_user_id
from app.main import app

USER_ID = UUID("00000000-0000-4000-8000-000000000001")
SKILL_ID = UUID("00000000-0000-4000-8000-000000000010")


class FakeEvidenceRepository:
    def __init__(self) -> None:
        self.claim_updates: list[tuple[UUID, int | None]] = []

    async def list_skills(self) -> list[dict[str, Any]]:
        return [
            {
                "id": SKILL_ID,
                "slug": "dsa-arrays-hashing",
                "name": "Arrays and Hashing",
                "category": "dsa",
                "half_life_days": 60,
            }
        ]

    async def list_user_skills(self, user_id: UUID) -> list[dict[str, Any]]:
        return [
            {
                **(await self.list_skills())[0],
                "claimed_level": 5 if self.claim_updates else None,
                "claimed_at": datetime(2026, 12, 1, tzinfo=UTC) if self.claim_updates else None,
                "proficiency": None,
                "confidence": 0.0,
                "evidence_count": 0,
                "last_evidence_at": None,
                "gap": None,
                "model_version": "beta-v1",
            }
        ]

    async def set_claimed_skills(
        self,
        user_id: UUID,
        claims: list[tuple[UUID, int | None]],
    ) -> None:
        self.claim_updates = claims

    async def list_skill_evidence(
        self,
        user_id: UUID,
        skill_id: UUID,
        *,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        return []


def _client(repository: FakeEvidenceRepository) -> TestClient:
    app.dependency_overrides[skills_api._repository] = lambda: repository
    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    return TestClient(app)


def test_skills_api_labels_empty_evidence_without_promoting_claims() -> None:
    repository = FakeEvidenceRepository()
    try:
        with _client(repository) as client:
            response = client.get("/api/v1/me/skills")

        assert response.status_code == 200
        skill = response.json()[0]
        assert skill["demonstrated"] is None
        assert skill["confidence"] == 0
        assert skill["evidence_count"] == 0
        assert skill["evidence_basis"] == "insufficient_evidence"
    finally:
        app.dependency_overrides.clear()


def test_claim_updates_are_separate_from_demonstrated_evidence() -> None:
    repository = FakeEvidenceRepository()
    try:
        with _client(repository) as client:
            response = client.put(
                "/api/v1/me/skills/claimed",
                json={"skills": [{"skill_id": str(SKILL_ID), "claimed_level": 5}]},
            )

        assert response.status_code == 200
        skill = response.json()[0]
        assert skill["claimed_level"] == 5
        assert skill["demonstrated"] is None
        assert skill["evidence_count"] == 0
        assert repository.claim_updates == [(SKILL_ID, 5)]
    finally:
        app.dependency_overrides.clear()


def test_claim_update_rejects_duplicate_and_unknown_skill_ids() -> None:
    repository = FakeEvidenceRepository()
    try:
        with _client(repository) as client:
            duplicate = client.put(
                "/api/v1/me/skills/claimed",
                json={
                    "skills": [
                        {"skill_id": str(SKILL_ID), "claimed_level": 2},
                        {"skill_id": str(SKILL_ID), "claimed_level": 3},
                    ]
                },
            )
            unknown = client.put(
                "/api/v1/me/skills/claimed",
                json={
                    "skills": [
                        {
                            "skill_id": "00000000-0000-4000-8000-000000000099",
                            "claimed_level": 2,
                        }
                    ]
                },
            )

        assert duplicate.status_code == 422
        assert unknown.status_code == 422
        assert repository.claim_updates == []
    finally:
        app.dependency_overrides.clear()


def test_evidence_lookup_rejects_unknown_skill() -> None:
    repository = FakeEvidenceRepository()
    try:
        with _client(repository) as client:
            response = client.get(
                "/api/v1/me/skills/00000000-0000-4000-8000-000000000099/evidence"
            )

        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()
