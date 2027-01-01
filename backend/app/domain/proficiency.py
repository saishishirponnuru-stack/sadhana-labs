from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from math import exp, pow
from typing import Literal

EvidenceSource = Literal[
    "drill",
    "mock",
    "defense",
    "leetcode_sync",
    "leetcode_manual",
    "quiz",
]
Difficulty = Literal["easy", "medium", "hard"]

PRIOR_ALPHA = 2.0
PRIOR_BETA = 2.0
MODEL_VERSION = "beta-v1"
SOURCE_WEIGHTS: dict[str, float] = {
    "mock": 1.0,
    "defense": 1.0,
    "quiz": 0.4,
    "leetcode_sync": 0.6,
    "leetcode_manual": 0.35,
}
DIFFICULTY_WEIGHTS: dict[str, float] = {
    "easy": 0.6,
    "medium": 1.0,
    "hard": 1.4,
}


@dataclass(frozen=True, slots=True)
class Evidence:
    score: float
    weight: float
    occurred_at: datetime
    supersedes_id: str | None = None
    event_id: str | None = None


@dataclass(frozen=True, slots=True)
class Proficiency:
    alpha: float
    beta: float
    evidence_count: int
    last_evidence_at: datetime | None
    model_version: str = MODEL_VERSION

    @property
    def posterior_mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def demonstrated(self) -> float | None:
        return self.posterior_mean if self.evidence_count else None

    @property
    def confidence(self) -> float:
        return 1 - exp(-max(0.0, self.alpha + self.beta - PRIOR_ALPHA - PRIOR_BETA) / 6)

    def claimed_gap(self, claimed_level: int | None) -> float | None:
        if claimed_level is not None and not 0 <= claimed_level <= 5:
            raise ValueError("claimed_level must be between 0 and 5")
        if claimed_level is None or self.demonstrated is None or self.confidence < 0.6:
            return None
        return claimed_level / 5 - self.demonstrated

    @property
    def placement_ready(self) -> bool:
        return (
            self.demonstrated is not None
            and self.confidence >= 0.6
            and self.demonstrated >= 0.8
        )


def calculate_evidence_weight(
    source: EvidenceSource,
    difficulty: Difficulty,
    *,
    timed: bool = False,
    hints_used: int = 0,
    solution_viewed: bool = False,
    repeated_within_7d: bool = False,
) -> float:
    if source not in {
        "drill",
        "mock",
        "defense",
        "leetcode_sync",
        "leetcode_manual",
        "quiz",
    }:
        raise ValueError("unsupported evidence source")
    if difficulty not in DIFFICULTY_WEIGHTS:
        raise ValueError("unsupported evidence difficulty")
    if source == "drill":
        source_weight = 0.8 if timed else 0.5
    else:
        source_weight = SOURCE_WEIGHTS[source]
    if hints_used < 0:
        raise ValueError("hints_used cannot be negative")

    integrity = 1.0
    if hints_used:
        integrity *= 0.5
    if solution_viewed:
        integrity *= 0.25
    if repeated_within_7d:
        integrity *= 0.3
    return min(1.5, source_weight * DIFFICULTY_WEIGHTS[difficulty] * integrity)


def recompute_proficiency(
    evidence: list[Evidence] | tuple[Evidence, ...],
    *,
    now: datetime,
    half_life_days: int,
    model_version: str = MODEL_VERSION,
) -> Proficiency:
    if half_life_days <= 0:
        raise ValueError("half_life_days must be positive")
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    current_time = now.astimezone(UTC)

    superseded_ids = {
        event.supersedes_id for event in evidence if event.supersedes_id is not None
    }
    active_events = [
        event
        for event in evidence
        if event.event_id is None or event.event_id not in superseded_ids
    ]

    alpha = PRIOR_ALPHA
    beta = PRIOR_BETA
    for event in active_events:
        if not 0 <= event.score <= 1:
            raise ValueError("evidence score must be between 0 and 1")
        if not 0 < event.weight <= 1.5:
            raise ValueError("evidence weight must be greater than 0 and at most 1.5")
        if event.occurred_at.tzinfo is None:
            raise ValueError("evidence timestamps must be timezone-aware")
        age_days = max(
            0.0,
            (current_time - event.occurred_at.astimezone(UTC)).total_seconds() / 86400,
        )
        decay = pow(0.5, age_days / half_life_days)
        alpha += event.weight * event.score * decay
        beta += event.weight * (1 - event.score) * decay

    last_evidence_at = max(
        (event.occurred_at for event in active_events),
        default=None,
    )
    return Proficiency(
        alpha=alpha,
        beta=beta,
        evidence_count=len(active_events),
        last_evidence_at=last_evidence_at,
        model_version=model_version,
    )
