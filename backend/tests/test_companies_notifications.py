from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.domain.companies import compute_gap_report, extract_skills_with_quotes, validate_public_url
from app.domain.notifications import ReminderPrefs, is_quiet_hour, schedule_daily_reminder
from app.main import app


def _headers() -> dict[str, str]:
    return {"Authorization": "Bearer demo"}


def test_ssrf_guard_blocks_internal_urls() -> None:
    validate_public_url("https://example.com/jobs/backend")
    for bad in [
        "http://127.0.0.1:8000/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost/secret",
        "file:///etc/passwd",
    ]:
        try:
            validate_public_url(bad)
            raise AssertionError(f"Expected SSRF guard to block {bad}")
        except ValueError:
            pass


def test_jd_extraction_quotes_and_gap_correctness() -> None:
    client = TestClient(app)
    jd = "We require strong Python and PostgreSQL skills. Experience with FastAPI is a plus."
    extracted = extract_skills_with_quotes(jd)
    skills = {e.skill for e in extracted}
    assert {"python", "postgresql", "fastapi"}.issubset(skills)
    assert all("Python" in e.quote or "FastAPI" in e.quote for e in extracted)

    created = client.post(
        "/companies",
        headers=_headers(),
        json={"name": "Acme", "role_title": "Backend Intern", "jd_text": jd},
    )
    assert created.status_code == 200
    cid = created.json()["id"]

    gap = client.get(f"/companies/{cid}/gap", headers=_headers()).json()
    assert all(item["status"] == "not_yet_assessed" for item in gap)

    # Direct domain check with demonstrated scores.
    from app.domain.companies import CompanyRecord

    rec = CompanyRecord.model_validate(created.json())
    scored_gap = compute_gap_report(rec, {"python": 0.85, "postgresql": 0.4})
    by_skill = {g.skill: g.status for g in scored_gap}
    assert by_skill["python"] == "meets_target"
    assert by_skill["postgresql"] == "gap"
    assert by_skill["fastapi"] == "not_yet_assessed"

    assert client.delete(f"/companies/{cid}", headers=_headers()).status_code == 200


def test_reminder_scheduling_defaults_2100_ist_and_quiet_hours() -> None:
    prefs = ReminderPrefs()
    assert prefs.daily_challenge_hour == 21
    assert prefs.daily_challenge_minute == 0
    assert prefs.email_enabled is False

    # 15:30 UTC == 21:00 IST (not quiet hours)
    evening_utc = datetime(2027, 1, 1, 15, 30, tzinfo=UTC)
    assert is_quiet_hour(evening_utc, prefs) is False
    rem = schedule_daily_reminder("u1", evening_utc, prefs)
    assert rem is not None
    assert rem.kind == "daily_challenge"

    # 19:00 UTC == 00:30 IST (quiet hours)
    night_utc = datetime(2027, 1, 1, 19, 0, tzinfo=UTC)
    assert is_quiet_hour(night_utc, prefs) is True
    assert schedule_daily_reminder("u1", night_utc, prefs) is None
