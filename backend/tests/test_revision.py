from datetime import UTC, datetime, timedelta

import pytest
from fsrs import Card

from app.domain.revision import schedule_review

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def test_fsrs_state_is_repeatable_with_fuzzing_disabled() -> None:
    card_state = Card(card_id=42, due=NOW).to_dict()
    review_time = NOW + timedelta(days=1)
    first = schedule_review(card_state, "Good", reviewed_at=review_time)
    repeated = schedule_review(card_state, "Good", reviewed_at=review_time)

    assert first.card_state == repeated.card_state
    assert first.due_at == repeated.due_at
    assert first.reviewed_at == review_time
    assert first.due_at > review_time


def test_fsrs_rating_changes_the_due_schedule() -> None:
    again = schedule_review(None, "Again", reviewed_at=NOW)
    good = schedule_review(None, "Good", reviewed_at=NOW)

    assert again.due_at < good.due_at


def test_empty_persisted_card_state_is_treated_as_a_new_fsrs_card() -> None:
    reviewed = schedule_review({}, "Good", reviewed_at=NOW)

    assert reviewed.card_state
    assert reviewed.due_at > NOW


def test_rejects_naive_timestamps_and_invalid_saved_state() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        schedule_review(None, "Good", reviewed_at=datetime(2026, 12, 1))
    with pytest.raises(ValueError, match="valid FSRS"):
        schedule_review({"unexpected": "state"}, "Good", reviewed_at=NOW)
