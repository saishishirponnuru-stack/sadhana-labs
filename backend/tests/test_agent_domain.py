from app.domain.agent import (
    STATE_VERSION,
    SpecialistInput,
    check_daily_budget,
    make_idempotency_key,
    needs_human_approval,
    route_deterministic,
    run_deterministic_specialist,
)


def test_deterministic_routing_all_specialists() -> None:
    assert (
        route_deterministic("Defend my repository architecture from commit history")
        == "project_defense"
    )
    assert (
        route_deterministic("Analyze this job description for skill gaps") == "company_intelligence"
    )
    assert route_deterministic("Start a mock HR behavioral interview") == "interviewer"
    assert route_deterministic("Give me a hint for this DP algorithm drill") == "dsa_coach"
    assert route_deterministic("Update my weekly study schedule and plan") == "learning_planner"
    assert route_deterministic("Summarize my career readiness progress") == "career_intelligence"


def test_explicit_action_overrides_keywords() -> None:
    assert (
        route_deterministic("dp tree graph", requested_action="company_gap")
        == "company_intelligence"
    )
    assert route_deterministic("hello", requested_action="dsa_hint") == "dsa_coach"


def test_approval_required_for_mutating_prompts() -> None:
    assert needs_human_approval("Update my plan for next week", False, "learning_planner") is True
    assert needs_human_approval("Explain BFS traversal", False, "dsa_coach") is False
    assert needs_human_approval("Explain BFS traversal", True, "dsa_coach") is True


def test_quota_and_per_run_cap_degrade_gracefully() -> None:
    under = check_daily_budget(
        used_today=2,
        daily_budget=10,
        model_name="flash-lite",
        llm_calls_in_run=0,
        max_calls_per_run=3,
    )
    assert under.allowed is True

    daily_exhausted = check_daily_budget(
        used_today=10,
        daily_budget=10,
        model_name="flash-lite",
        llm_calls_in_run=0,
        max_calls_per_run=3,
    )
    assert daily_exhausted.allowed is False
    assert "429 fallback" in (daily_exhausted.reason or "")

    run_capped = check_daily_budget(
        used_today=1,
        daily_budget=10,
        model_name="flash-lite",
        llm_calls_in_run=3,
        max_calls_per_run=3,
    )
    assert run_capped.allowed is False
    assert "Per-run LLM call cap" in (run_capped.reason or "")


def test_idempotency_key_is_stable() -> None:
    k1 = make_idempotency_key("t-1", "route", {"a": 1, "b": 2})
    k2 = make_idempotency_key("t-1", "route", {"b": 2, "a": 1})
    assert k1 == k2


def test_golden_smoke_evals_deterministic_specialists() -> None:
    # 1. DSA Coach gives hints, never a full solution.
    dsa = run_deterministic_specialist(
        SpecialistInput(
            specialist="dsa_coach",
            user_id="u1",
            prompt="Help me solve Two Sum",
            state_version=STATE_VERSION,
            idempotency_key="k1",
        )
    )
    assert "hint" in dsa.summary.lower()
    assert "no full solution" in dsa.summary.lower()

    # 2. Project defense states insufficient evidence plainly when no chunks exist.
    defense = run_deterministic_specialist(
        SpecialistInput(
            specialist="project_defense",
            user_id="u1",
            prompt="Defend my repo",
            idempotency_key="k2",
        )
    )
    assert "insufficient" in defense.summary.lower()

    # 3. Career intelligence keeps claims separate from evidence.
    career = run_deterministic_specialist(
        SpecialistInput(
            specialist="career_intelligence",
            user_id="u1",
            prompt="What is my readiness?",
            idempotency_key="k3",
        )
    )
    assert "not yet assessed" in " ".join(career.recommendations).lower()
    assert "separate" in career.summary.lower()
