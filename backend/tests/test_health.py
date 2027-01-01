from fastapi.testclient import TestClient

from app.main import app


def test_health_is_public_and_returns_ok() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


def test_readiness_discloses_disabled_local_providers_without_secrets() -> None:
    response = TestClient(app).get("/health/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["providers"] == {
        "database": False,
        "supabase_auth": False,
        "gemini": False,
        "sandbox": False,
        "leetcode": False,
        "github_connect": False,
        "embeddings": False,
    }
    assert "secret" not in response.text.lower()


def test_unknown_route_uses_error_envelope() -> None:
    response = TestClient(app).get("/not-a-route")

    assert response.status_code == 404
    assert set(response.json()) == {"code", "message", "details"}
