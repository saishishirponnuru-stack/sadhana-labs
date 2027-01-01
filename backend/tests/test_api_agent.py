from fastapi.testclient import TestClient

from app.main import app


def _demo_headers() -> dict[str, str]:
    return {"Authorization": "Bearer demo"}


def test_agent_run_sse_streams_progress_heartbeat_and_result() -> None:
    client = TestClient(app)
    with client.stream(
        "POST",
        "/agent/run",
        headers=_demo_headers(),
        json={"prompt": "Give me a hint for this DP drill", "requested_action": "auto"},
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        body = "".join(response.iter_text())
        assert "event: progress" in body
        assert ": heartbeat" in body
        assert "event: result" in body
        assert "dsa_coach" in body


def test_agent_interrupt_and_resume_approval_flow() -> None:
    client = TestClient(app)
    with client.stream(
        "POST",
        "/agent/run",
        headers=_demo_headers(),
        json={"prompt": "Update my plan for this week", "requires_approval": True},
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
        assert "event: approval_required" in body

    approvals_resp = client.get("/approvals?status=pending", headers=_demo_headers())
    assert approvals_resp.status_code == 200
    approvals = approvals_resp.json()
    assert len(approvals) >= 1
    approval_id = approvals[0]["id"]

    decide_resp = client.post(
        f"/approvals/{approval_id}/decide",
        headers=_demo_headers(),
        json={"decision": "approved"},
    )
    assert decide_resp.status_code == 200
    decided = decide_resp.json()
    assert decided["approval"]["status"] == "approved"
    assert decided["run_status"] == "completed"


def test_agent_endpoints_require_auth() -> None:
    client = TestClient(app)
    assert client.get("/approvals").status_code == 401
    assert client.post("/agent/run", json={"prompt": "hello"}).status_code == 401
