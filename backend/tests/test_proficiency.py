from datetime import UTC, datetime, timedelta

import pytest

from app.domain.proficiency import (
    Evidence,
    calculate_evidence_weight,
    recompute_proficiency,
)

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def test_prior_and_single_success_and_failure() -> None:
    prior = recompute_proficiency([], now=NOW, half_life_days=60)
    success = recompute_proficiency(
        [Evidence(score=1, weight=1, occurred_at=NOW)],
        now=NOW,
        half_life_days=60,
    )
    failure = recompute_proficiency(
        [Evidence(score=0, weight=1, occurred_at=NOW)],
        now=NOW,
        half_life_days=60,
    )

    assert prior.alpha == prior.beta == 2
    assert prior.demonstrated is None
    assert prior.confidence == 0
    assert success.posterior_mean == pytest.approx(3 / 5)
    assert failure.posterior_mean == pytest.approx(2 / 5)
    assert success.evidence_count == failure.evidence_count == 1


def test_evidence_decays_by_half_life() -> None:
    event = Evidence(
        score=1,
        weight=1,
        occurred_at=NOW - timedelta(days=60),
    )
    result = recompute_proficiency([event], now=NOW, half_life_days=60)

    assert result.alpha == pytest.approx(2.5)
    assert result.beta == 2


def test_integrity_penalties_reduce_evidence_weight() -> None:
    clean = calculate_evidence_weight("drill", "hard", timed=True)
    with_hint = calculate_evidence_weight(
        "drill",
        "hard",
        timed=True,
        hints_used=1,
    )

    assert clean == pytest.approx(1.12)
    assert with_hint == pytest.approx(clean * 0.5)
    assert calculate_evidence_weight(
        "mock",
        "hard",
        solution_viewed=True,
        repeated_within_7d=True,
    ) == pytest.approx(1.4 * 0.25 * 0.3)
    assert calculate_evidence_weight("defense", "hard") <= 1.5


def test_replay_is_deterministic_and_superseding_replaces_prior_event() -> None:
    events = [
        Evidence(score=1, weight=0.8, occurred_at=NOW, event_id="original"),
        Evidence(
            score=0,
            weight=0.8,
            occurred_at=NOW,
            event_id="correction",
            supersedes_id="original",
        ),
    ]
    first = recompute_proficiency(events, now=NOW, half_life_days=60)
    second = recompute_proficiency(events, now=NOW, half_life_days=60)

    assert first == second
    assert first.evidence_count == 1
    assert first.posterior_mean == pytest.approx(2 / 4.8)


def test_claimed_gap_requires_confident_demonstrated_evidence() -> None:
    low_confidence = recompute_proficiency(
        [Evidence(score=1, weight=0.4, occurred_at=NOW)],
        now=NOW,
        half_life_days=60,
    )
    enough_evidence = recompute_proficiency(
        [Evidence(score=1, weight=1, occurred_at=NOW) for _ in range(6)],
        now=NOW,
        half_life_days=60,
    )

    assert low_confidence.claimed_gap(5) is None
    assert enough_evidence.claimed_gap(5) == pytest.approx(0.2)
