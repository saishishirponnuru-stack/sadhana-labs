from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

CandidateKind = Literal[
    "revision",
    "drill",
    "daily_challenge",
    "defense",
    "mock",
    "other",
]
RequiredSlot = Literal["frontier_drill", "daily_challenge", "rotation"]

PRIORITY_WEIGHTS = {
    "weakness": 0.35,
    "due_revision": 0.25,
    "deadline_urgency": 0.20,
    "company_gap": 0.10,
    "streak_risk": 0.10,
}


@dataclass(frozen=True, slots=True)
class PlanCandidate:
    id: str
    kind: CandidateKind
    title: str
    est_minutes: int
    weakness: float = 0.0
    due_revision: float = 0.0
    deadline_urgency: float = 0.0
    company_gap: float = 0.0
    streak_risk: float = 0.0
    required_slot: RequiredSlot | None = None
    due_at: datetime | None = None
    rationale: str | None = None

    def __post_init__(self) -> None:
        if self.est_minutes <= 0:
            raise ValueError("est_minutes must be positive")
        for name in PRIORITY_WEIGHTS:
            value = getattr(self, name)
            if not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")

    @property
    def priority_score(self) -> float:
        return (
            PRIORITY_WEIGHTS["weakness"] * self.weakness
            + PRIORITY_WEIGHTS["due_revision"] * self.due_revision
            + PRIORITY_WEIGHTS["deadline_urgency"] * self.deadline_urgency
            + PRIORITY_WEIGHTS["company_gap"] * self.company_gap
            + PRIORITY_WEIGHTS["streak_risk"] * self.streak_risk
        )


@dataclass(frozen=True, slots=True)
class PlannedItem:
    candidate: PlanCandidate
    priority_score: float
    rationale: str


@dataclass(frozen=True, slots=True)
class DailyPlan:
    items: tuple[PlannedItem, ...]
    budget_minutes: int
    total_minutes: int
    omitted_required_slots: tuple[str, ...]


def _rationale(candidate: PlanCandidate) -> str:
    if candidate.rationale:
        return candidate.rationale
    if candidate.required_slot == "frontier_drill":
        return "Builds evidence at the next available DSA practice frontier."
    if candidate.required_slot == "daily_challenge":
        return "The current daily challenge is available and not yet marked complete."
    if candidate.required_slot == "rotation":
        return "Today's rotation includes a mock or project-defense practice slot."
    if candidate.kind == "revision":
        return "This revision is due for spaced review."
    component = max(PRIORITY_WEIGHTS, key=lambda name: getattr(candidate, name))
    messages = {
        "weakness": "Prioritizes a skill with a demonstrated evidence gap.",
        "due_revision": "Supports upcoming spaced revision.",
        "deadline_urgency": "Responds to an approaching recruitment deadline.",
        "company_gap": "Targets a skill gap grounded in a selected role.",
        "streak_risk": "Supports the current practice cadence.",
    }
    return messages[component]


def build_daily_plan(
    candidates: list[PlanCandidate] | tuple[PlanCandidate, ...],
    *,
    budget_minutes: int = 120,
) -> DailyPlan:
    if budget_minutes <= 0:
        raise ValueError("budget_minutes must be positive")
    candidate_ids = [item.id for item in candidates]
    if len(candidate_ids) != len(set(candidate_ids)):
        raise ValueError("candidate IDs must be unique")

    selected: list[PlanCandidate] = []
    selected_ids: set[str] = set()
    remaining = budget_minutes
    omitted: list[str] = []

    due_revisions = sorted(
        (item for item in candidates if item.kind == "revision"),
        key=lambda item: (
            item.due_at is None,
            item.due_at or datetime.max.replace(tzinfo=UTC),
            -item.priority_score,
            item.id,
        ),
    )
    for item in due_revisions:
        if item.est_minutes <= remaining:
            selected.append(item)
            selected_ids.add(item.id)
            remaining -= item.est_minutes
        else:
            omitted.append(f"revision:{item.id}")

    required_order: tuple[RequiredSlot, ...] = (
        "frontier_drill",
        "daily_challenge",
        "rotation",
    )
    for slot in required_order:
        options = sorted(
            (
                item
                for item in candidates
                if item.required_slot == slot and item.id not in selected_ids
            ),
            key=lambda item: (-item.priority_score, item.id),
        )
        if not options:
            continue
        selected_item = options[0]
        if selected_item.est_minutes > remaining:
            omitted.append(slot)
            continue
        selected.append(selected_item)
        selected_ids.add(selected_item.id)
        remaining -= selected_item.est_minutes

    additional = sorted(
        (item for item in candidates if item.id not in selected_ids),
        key=lambda item: (-item.priority_score, item.id),
    )
    for item in additional:
        if item.required_slot is not None:
            continue
        if item.est_minutes <= remaining:
            selected.append(item)
            selected_ids.add(item.id)
            remaining -= item.est_minutes

    planned = tuple(
        PlannedItem(
            candidate=item,
            priority_score=round(item.priority_score, 6),
            rationale=_rationale(item),
        )
        for item in selected
    )
    return DailyPlan(
        items=planned,
        budget_minutes=budget_minutes,
        total_minutes=sum(item.candidate.est_minutes for item in planned),
        omitted_required_slots=tuple(omitted),
    )
