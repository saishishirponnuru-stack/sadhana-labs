from __future__ import annotations

from datetime import UTC, datetime, time
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

IST = ZoneInfo("Asia/Kolkata")
DEFAULT_DAILY_REMINDER_TIME = time(21, 0)


class NotificationRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    kind: Literal["daily_challenge", "revision_due", "deadline", "sync_failure", "approval_pending"]
    title: str
    body: str
    due_at: datetime | None = None
    read_at: datetime | None = None
    channel: Literal["in_app", "email"] = "in_app"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ReminderPrefs(BaseModel):
    daily_challenge_hour: int = 21
    daily_challenge_minute: int = 0
    timezone: str = "Asia/Kolkata"
    quiet_hours_start: int = 23
    quiet_hours_end: int = 7
    email_enabled: bool = False


def is_quiet_hour(now: datetime, prefs: ReminderPrefs) -> bool:
    local = now.astimezone(ZoneInfo(prefs.timezone))
    hour = local.hour
    if prefs.quiet_hours_start > prefs.quiet_hours_end:
        return hour >= prefs.quiet_hours_start or hour < prefs.quiet_hours_end
    return prefs.quiet_hours_start <= hour < prefs.quiet_hours_end


def schedule_daily_reminder(
    user_id: str, now: datetime, prefs: ReminderPrefs
) -> NotificationRecord | None:
    if is_quiet_hour(now, prefs):
        return None
    tz = ZoneInfo(prefs.timezone)
    local_now = now.astimezone(tz)
    due = local_now.replace(
        hour=prefs.daily_challenge_hour,
        minute=prefs.daily_challenge_minute,
        second=0,
        microsecond=0,
    )
    return NotificationRecord(
        user_id=user_id,
        kind="daily_challenge",
        title="Daily challenge reminder",
        body="Complete today's daily problem and due FSRS revisions.",
        due_at=due,
        channel="in_app",
    )
