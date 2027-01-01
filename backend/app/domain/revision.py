from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, cast

from fsrs import Card, Rating, Scheduler
from fsrs.card import CardDict

RevisionRating = Literal["Again", "Hard", "Good", "Easy"]
RATINGS: dict[RevisionRating, Rating] = {
    "Again": Rating.Again,
    "Hard": Rating.Hard,
    "Good": Rating.Good,
    "Easy": Rating.Easy,
}


@dataclass(frozen=True, slots=True)
class RevisionResult:
    card_state: dict[str, object]
    due_at: datetime
    reviewed_at: datetime
    rating: RevisionRating


def schedule_review(
    card_state: Mapping[str, object] | None,
    rating: RevisionRating,
    *,
    reviewed_at: datetime,
) -> RevisionResult:
    if reviewed_at.tzinfo is None:
        raise ValueError("reviewed_at must be timezone-aware")

    try:
        card = (
            Card.from_dict(cast(CardDict, dict(card_state)))
            if card_state is not None
            else Card()
        )
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("card_state is not a valid FSRS card") from error

    reviewed_time = reviewed_at.astimezone(UTC)
    scheduler = Scheduler(desired_retention=0.90, enable_fuzzing=False)
    updated_card, _ = scheduler.review_card(
        card,
        RATINGS[rating],
        review_datetime=reviewed_time,
    )
    if updated_card.due is None:
        raise RuntimeError("FSRS did not return a due date for the reviewed card")
    return RevisionResult(
        card_state=dict(updated_card.to_dict()),
        due_at=updated_card.due,
        reviewed_at=reviewed_time,
        rating=rating,
    )
