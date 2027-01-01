from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api import github as github_api
from app.core.config import Settings
from app.core.crypto import decrypt_token, encrypt_token
from app.core.security import get_current_user_id
from app.main import app

USER_ID = UUID("00000000-0000-4000-8000-000000000001")
REPO_ID = UUID("90000000-0000-4000-8000-000000000001")
JOB_ID = UUID("90000000-0000-4000-8000-000000000002")
TOKEN = "github_pat_test_fixture_token_which_is_not_real"
KEY = base64.urlsafe_b64encode(b"a" * 32).decode("ascii")


class FakeRepository:
    def __init__(self) -> None:
        self.envelope: str | None = None
        self.expiry: datetime | None = None
        self.selected = {
            "id": REPO_ID,
            "owner": "fixture-owner",
            "name": "fixture-repo",
            "default_branch": "main",
            "indexed_sha": None,
            "status": "connected",
            "last_indexed_at": None,
            "file_count": 0,
            "chunk_count": 0,
            "excluded_count": 0,
        }
        self.enqueue_count = 0
        self.hybrid_search_calls: list[dict[str, Any]] = []

    async def save_connection(
        self,
        user_id: UUID,
        encrypted_pat: str,
        expires_at: datetime,
    ) -> None:
        assert user_id == USER_ID
        self.envelope = encrypted_pat
        self.expiry = expires_at

    async def connection(self, user_id: UUID) -> dict[str, Any]:
        assert user_id == USER_ID
        if self.envelope is None:
            raise AssertionError("Connection should be set up in this test.")
        return {"encrypted_pat": self.envelope, "expires_at": self.expiry}

    async def connection_status(self, user_id: UUID) -> dict[str, Any]:
        return {"connected": self.envelope is not None, "expires_at": self.expiry}

    async def selected_repositories(self, user_id: UUID) -> list[dict[str, Any]]:
        return [self.selected] if self.envelope else []

    async def select_repository(
        self,
        user_id: UUID,
        *,
        owner: str,
        name: str,
        default_branch: str | None,
    ) -> dict[str, Any]:
        self.selected.update(
            owner=owner,
            name=name,
            default_branch=default_branch,
        )
        return self.selected

    async def get_repository(self, user_id: UUID, repo_id: UUID) -> dict[str, Any]:
        assert user_id == USER_ID
        assert repo_id == REPO_ID
        return self.selected

    async def enqueue_index(self, user_id: UUID, repo_id: UUID) -> UUID:
        self.enqueue_count += 1
        return JOB_ID

    async def update_repository_status(
        self,
        user_id: UUID,
        repo_id: UUID,
        status: str,
    ) -> None:
        self.selected["status"] = status

    async def hybrid_search(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.hybrid_search_calls.append(kwargs)
        return [
            {
                "chunk_id": UUID("90000000-0000-4000-8000-000000000010"),
                "repo_id": REPO_ID,
                "owner": "fixture-owner",
                "name": "fixture-repo",
                "path": "src/main.py",
                "start_line": 1,
                "end_line": 3,
                "content": "Fixture-only implementation evidence.",
                "rrf_score": 0.02,
                "source_sha": "commit-fixture",
            }
        ]


class FakeGitHub:
    async def validate_token(self, token: str) -> str:
        assert token == TOKEN
        return "fixture-owner"

    async def list_repositories(self, token: str) -> list[object]:
        return []

    async def get_repository(
        self,
        token: str,
        owner: str,
        name: str,
    ) -> Any:
        return type(
            "Repository",
            (),
            {
                "owner": owner,
                "name": name,
                "default_branch": "main",
                "private": True,
            },
        )()


class FakeEmbeddings:
    async def embed(self, texts: list[str]) -> list[list[float]]:
        assert texts == ["How is the project initialized?"]
        return [[0.0] * 768]


def _client(
    repository: FakeRepository,
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> TestClient:
    app.dependency_overrides[github_api._repository] = lambda: repository
    app.dependency_overrides[github_api._settings] = lambda: settings
    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    monkeypatch.setattr(github_api, "GitHubProvider", lambda: FakeGitHub())
    return TestClient(app)


def test_github_connect_encrypts_token_and_never_returns_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    settings = Settings(token_encryption_key=SecretStr(KEY))
    expiry = (datetime.now(UTC) + timedelta(days=30)).isoformat()
    try:
        with _client(repository, monkeypatch, settings) as client:
            response = client.post(
                "/api/v1/github/connect",
                json={"pat": TOKEN, "expires_at": expiry},
            )
        assert response.status_code == 201
        assert response.json()["login"] == "fixture-owner"
        assert TOKEN not in response.text
        assert repository.envelope is not None
        assert TOKEN not in repository.envelope
        assert decrypt_token(repository.envelope, KEY) == TOKEN
    finally:
        app.dependency_overrides.clear()


def test_github_connect_requires_encryption_before_contacting_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    settings = Settings()

    def unexpected_provider() -> FakeGitHub:
        raise AssertionError("GitHub must not be contacted without token encryption.")

    try:
        with _client(repository, monkeypatch, settings) as client:
            monkeypatch.setattr(github_api, "GitHubProvider", unexpected_provider)
            response = client.post(
                "/api/v1/github/connect",
                json={
                    "pat": TOKEN,
                    "expires_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
                },
            )
        assert response.status_code == 503
        assert response.json()["code"] == "github_encryption_not_configured"
        assert repository.envelope is None
    finally:
        app.dependency_overrides.clear()


def test_index_requires_separate_external_processing_consent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    repository.envelope = encrypt_token(TOKEN, KEY)
    repository.expiry = datetime.now(UTC) + timedelta(days=30)
    try:
        with _client(
            repository,
            monkeypatch,
            Settings(
                token_encryption_key=SecretStr(KEY),
                gemini_api_key=SecretStr("fixture-gemini-key"),
                gemini_embedding_model="fixture-embedding-model",
            ),
        ) as client:
            response = client.post(
                f"/api/v1/github/repositories/{REPO_ID}/index",
                json={"confirm_external_processing": False},
            )
        assert response.status_code == 400
        assert response.json()["code"] == "external_processing_confirmation_required"
        assert repository.enqueue_count == 0
    finally:
        app.dependency_overrides.clear()


def test_index_enqueues_only_owned_selected_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    repository.envelope = encrypt_token(TOKEN, KEY)
    repository.expiry = datetime.now(UTC) + timedelta(days=30)
    launched: list[tuple[UUID, UUID]] = []

    async def fake_index_job(user_id: UUID, job_id: UUID) -> None:
        launched.append((user_id, job_id))

    monkeypatch.setattr(github_api, "_run_index_job", fake_index_job)
    try:
        with _client(
            repository,
            monkeypatch,
            Settings(
                token_encryption_key=SecretStr(KEY),
                gemini_api_key=SecretStr("fixture-gemini-key"),
                gemini_embedding_model="fixture-embedding-model",
            ),
        ) as client:
            response = client.post(
                f"/api/v1/github/repositories/{REPO_ID}/index",
                json={"confirm_external_processing": True},
            )
        assert response.status_code == 202
        assert response.json()["id"] == str(JOB_ID)
        assert launched == [(USER_ID, JOB_ID)]
        assert repository.enqueue_count == 1
    finally:
        app.dependency_overrides.clear()


def test_search_requires_external_processing_consent_and_returns_citations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = FakeRepository()
    monkeypatch.setattr(
        github_api,
        "GeminiEmbeddingProvider",
        lambda **_kwargs: FakeEmbeddings(),
    )
    try:
        with _client(
            repository,
            monkeypatch,
            Settings(
                gemini_api_key=SecretStr("fixture-gemini-key"),
                gemini_embedding_model="fixture-embedding-model",
            ),
        ) as client:
            denied = client.post(
                "/api/v1/github/search",
                json={
                    "query": "How is the project initialized?",
                    "confirm_external_processing": False,
                },
            )
            response = client.post(
                "/api/v1/github/search",
                json={
                    "query": "How is the project initialized?",
                    "confirm_external_processing": True,
                    "repo_id": str(REPO_ID),
                },
            )
        assert denied.status_code == 400
        assert response.status_code == 200
        assert response.json()["results"][0]["path"] == "src/main.py"
        assert response.json()["results"][0]["commit_sha"] == "commit-fixture"
        assert repository.hybrid_search_calls[0]["user_id"] == USER_ID
        assert repository.hybrid_search_calls[0]["repo_id"] == REPO_ID
    finally:
        app.dependency_overrides.clear()
