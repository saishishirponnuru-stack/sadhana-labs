from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.domain.proficiency import calculate_evidence_weight

_USERNAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_SUBMISSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


class AcceptedSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_id: str = Field(min_length=1, max_length=128)
    title_slug: str = Field(min_length=1, max_length=160)
    title: str = Field(min_length=1, max_length=240)
    difficulty: Literal["easy", "medium", "hard"]
    accepted_at: datetime

    @field_validator("submission_id")
    @classmethod
    def valid_submission_id(cls, value: str) -> str:
        if not _SUBMISSION_ID.fullmatch(value):
            raise ValueError("Invalid submission identifier.")
        return value

    @field_validator("title_slug")
    @classmethod
    def valid_title_slug(cls, value: str) -> str:
        if not _SLUG.fullmatch(value):
            raise ValueError("Invalid problem slug.")
        return value

    @field_validator("title")
    @classmethod
    def normalized_title(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("A title is required.")
        return normalized

    @field_validator("accepted_at")
    @classmethod
    def timezone_required(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Accepted timestamps must include a timezone.")
        normalized = value.astimezone(UTC)
        if normalized > datetime.now(UTC) + timedelta(minutes=5):
            raise ValueError("Accepted timestamps cannot be in the future.")
        return normalized


class DailyChallenge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_date: date
    title_slug: str = Field(min_length=1, max_length=160)
    title: str = Field(min_length=1, max_length=240)
    difficulty: Literal["easy", "medium", "hard"]
    link: str

    @field_validator("title_slug")
    @classmethod
    def valid_title_slug(cls, value: str) -> str:
        if not _SLUG.fullmatch(value):
            raise ValueError("Invalid problem slug.")
        return value


def validate_username(username: str) -> str:
    normalized = username.strip()
    if not _USERNAME.fullmatch(normalized):
        raise ValueError("Username must be 1-64 letters, numbers, underscores, or hyphens.")
    return normalized


def evidence_weight(
    source: Literal["leetcode_sync", "leetcode_manual"],
    difficulty: Literal["easy", "medium", "hard"],
    *,
    repeated_within_7d: bool,
) -> float:
    return calculate_evidence_weight(
        source,
        difficulty,
        repeated_within_7d=repeated_within_7d,
    )


def parse_manual_import(
    content: str,
    file_format: Literal["csv", "json"],
) -> list[AcceptedSubmission]:
    try:
        if file_format == "json":
            raw: object = json.loads(content)
        else:
            reader = csv.DictReader(io.StringIO(content, newline=""))
            expected = {
                "submission_id",
                "title_slug",
                "title",
                "difficulty",
                "accepted_at",
                "confirmed",
            }
            if reader.fieldnames is None or set(reader.fieldnames) != expected:
                raise ValueError("CSV headers must match the documented import format.")
            rows = list(reader)
            if any(row.get("confirmed", "").strip().lower() != "true" for row in rows):
                raise ValueError("Every imported submission must be explicitly confirmed.")
            raw = [
                {key: value for key, value in row.items() if key != "confirmed"}
                | {"confirmed": True}
                for row in rows
            ]

        if not isinstance(raw, list) or not 1 <= len(raw) <= 100:
            raise ValueError("Import must contain between 1 and 100 submissions.")

        submissions: list[AcceptedSubmission] = []
        for item in raw:
            if not isinstance(item, dict) or item.pop("confirmed", None) is not True:
                raise ValueError("Every imported submission must be explicitly confirmed.")
            submissions.append(AcceptedSubmission.model_validate(item))
        return submissions
    except (json.JSONDecodeError, csv.Error, ValidationError) as error:
        raise ValueError(
            "Import data is malformed or contains invalid submission metadata."
        ) from error


def calculate_current_streak(
    accepted_at: list[datetime],
    timezone: str,
    *,
    today: date | None = None,
) -> int:
    zone = ZoneInfo(timezone)
    local_today = today or datetime.now(zone).date()
    active_days = {timestamp.astimezone(zone).date() for timestamp in accepted_at}
    return calculate_streak_from_days(active_days, local_today)


def calculate_streak_from_days(active_days: set[date], today: date) -> int:
    cursor = today
    if cursor not in active_days:
        cursor -= timedelta(days=1)

    streak = 0
    while cursor in active_days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak
