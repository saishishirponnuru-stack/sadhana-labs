from datetime import UTC, datetime

import pytest

from app.domain.planner import PlanCandidate, build_daily_plan

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def test_prioritizes_due_revisions_and_required_practice_within_budget() -> None:
    candidates = [
        PlanCandidate(
            id="revision",
            kind="revision",
            title="Review a due concept",
            est_minutes=15,
            due_revision=1,
            due_at=NOW,
        ),
        PlanCandidate(
            id="frontier",
            kind="drill",
            title="Practice an available DSA problem",
            est_minutes=45,
            weakness=0.8,
            required_slot="frontier_drill",
        ),
        PlanCandidate(
            id="daily",
            kind="daily_challenge",
            title="Complete the current challenge",
            est_minutes=25,
            required_slot="daily_challenge",
        ),
        PlanCandidate(
            id="rotation",
            kind="mock",
            title="Practice a mock interview",
            est_minutes=30,
            required_slot="rotation",
        ),
    ]

    plan = build_daily_plan(candidates, budget_minutes=120)

    assert [item.candidate.id for item in plan.items] == [
        "revision",
        "frontier",
        "daily",
        "rotation",
    ]
    assert plan.total_minutes == 115
    assert plan.total_minutes <= plan.budget_minutes
    assert all(item.rationale for item in plan.items)


def test_does_not_invent_missing_required_candidates_or_exceed_budget() -> None:
    candidates = [
        PlanCandidate(
            id="due-soon",
            kind="revision",
            title="Review a real due card",
            est_minutes=20,
            due_at=NOW,
        ),
        PlanCandidate(
            id="available",
            kind="other",
            title="Use remaining practice time",
            est_minutes=15,
            weakness=0.5,
        ),
    ]

    plan = build_daily_plan(candidates, budget_minutes=40)

    assert [item.candidate.id for item in plan.items] == ["due-soon", "available"]
    assert plan.omitted_required_slots == ()
    assert plan.total_minutes == 35


def test_deadline_and_skill_weakness_factors_drive_deterministic_order() -> None:
    plan = build_daily_plan(
        [
            PlanCandidate(
                id="weakness",
                kind="other",
                title="Practice an evidenced weak skill",
                est_minutes=20,
                weakness=1,
            ),
            PlanCandidate(
                id="deadline",
                kind="other",
                title="Prepare for a near deadline",
                est_minutes=20,
                deadline_urgency=1,
            ),
        ],
        budget_minutes=40,
    )

    assert [item.candidate.id for item in plan.items] == ["weakness", "deadline"]
    assert [item.priority_score for item in plan.items] == pytest.approx([0.35, 0.20])


def test_reports_required_slot_that_cannot_fit_and_validates_budget() -> None:
    plan = build_daily_plan(
        [
            PlanCandidate(
                id="drill",
                kind="drill",
                title="Available drill",
                est_minutes=30,
                required_slot="frontier_drill",
            )
        ],
        budget_minutes=20,
    )

    assert plan.items == ()
    assert plan.omitted_required_slots == ("frontier_drill",)
    with pytest.raises(ValueError, match="budget_minutes"):
        build_daily_plan([], budget_minutes=0)


def test_candidate_rejects_out_of_range_scoring_inputs() -> None:
    with pytest.raises(ValueError, match="weakness"):
        PlanCandidate(
            id="invalid",
            kind="other",
            title="Invalid",
            est_minutes=10,
            weakness=1.1,
        )
