from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from app.domain.agent import (
    AgentState,
    ApprovalStatus,
    RunStatus,
    default_approval_expiry,
)


class ApprovalRecord(BaseModel):
    id: str
    user_id: str
    thread_id: str
    payload: dict[str, Any]
    status: ApprovalStatus = ApprovalStatus.PENDING
    expires_at: datetime
    decided_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AgentRunRecord(BaseModel):
    id: str
    user_id: str
    thread_id: str
    kind: str
    status: RunStatus
    input: dict[str, Any]
    output: dict[str, Any] = Field(default_factory=dict)
    llm_calls: int = 0
    tokens: dict[str, int] = Field(default_factory=dict)
    latency_ms: int | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class InMemoryAgentStore:
    """User-scoped in-memory store for fixture/test mode mirroring the Postgres schema."""

    def __init__(self) -> None:
        self.checkpoints: dict[tuple[str, str], AgentState] = {}
        self.runs: dict[str, AgentRunRecord] = {}
        self.approvals: dict[str, ApprovalRecord] = {}
        self.usage: dict[tuple[str, str, date], int] = {}
        self.executed_idempotency_keys: set[str] = set()

    def save_checkpoint(self, state: AgentState) -> None:
        state.updated_at = datetime.now(UTC)
        self.checkpoints[(state.user_id, state.thread_id)] = state.model_copy(deep=True)

    def get_checkpoint(self, user_id: str, thread_id: str) -> AgentState | None:
        found = self.checkpoints.get((user_id, thread_id))
        return found.model_copy(deep=True) if found else None

    def save_run(self, record: AgentRunRecord) -> AgentRunRecord:
        record.updated_at = datetime.now(UTC)
        self.runs[record.id] = record
        return record

    def create_approval(
        self,
        user_id: str,
        thread_id: str,
        payload: dict[str, Any],
    ) -> ApprovalRecord:
        record = ApprovalRecord(
            id=str(uuid4()),
            user_id=user_id,
            thread_id=thread_id,
            payload=payload,
            status=ApprovalStatus.PENDING,
            expires_at=default_approval_expiry(),
        )
        self.approvals[record.id] = record
        return record

    def list_approvals(
        self,
        user_id: str,
        status: ApprovalStatus | None = None,
    ) -> list[ApprovalRecord]:
        items = [a for a in self.approvals.values() if a.user_id == user_id]
        if status is not None:
            items = [a for a in items if a.status == status]
        items.sort(key=lambda a: a.created_at, reverse=True)
        return items

    def get_approval(self, user_id: str, approval_id: str) -> ApprovalRecord | None:
        item = self.approvals.get(approval_id)
        if item is None or item.user_id != user_id:
            return None
        return item

    def decide_approval(
        self,
        user_id: str,
        approval_id: str,
        decision: Literal["approved", "rejected"],
    ) -> ApprovalRecord | None:
        item = self.get_approval(user_id, approval_id)
        if item is None:
            return None
        if item.status != ApprovalStatus.PENDING:
            return item
        item.status = ApprovalStatus.APPROVED if decision == "approved" else ApprovalStatus.REJECTED
        item.decided_at = datetime.now(UTC)
        return item

    def get_daily_usage(self, user_id: str, model: str, day: date | None = None) -> int:
        d = day or datetime.now(UTC).date()
        return self.usage.get((user_id, model, d), 0)

    def increment_daily_usage(
        self,
        user_id: str,
        model: str,
        calls: int = 1,
        day: date | None = None,
    ) -> int:
        d = day or datetime.now(UTC).date()
        key = (user_id, model, d)
        self.usage[key] = self.usage.get(key, 0) + calls
        return self.usage[key]

    def has_executed(self, key: str) -> bool:
        return key in self.executed_idempotency_keys

    def mark_executed(self, key: str) -> None:
        self.executed_idempotency_keys.add(key)

    def dump_snapshot(self) -> dict[str, Any]:
        """Serialize store state to JSON-safe dict for restart-survival testing/persistence."""
        return {
            "checkpoints": [s.model_dump(mode="json") for s in self.checkpoints.values()],
            "runs": [r.model_dump(mode="json") for r in self.runs.values()],
            "approvals": [a.model_dump(mode="json") for a in self.approvals.values()],
            "executed_idempotency_keys": sorted(self.executed_idempotency_keys),
        }

    @classmethod
    def from_snapshot(cls, snapshot: dict[str, Any]) -> InMemoryAgentStore:
        store = cls()
        for raw_cp in snapshot.get("checkpoints", []):
            cp = AgentState.model_validate(raw_cp)
            store.checkpoints[(cp.user_id, cp.thread_id)] = cp
        for raw_run in snapshot.get("runs", []):
            run = AgentRunRecord.model_validate(raw_run)
            store.runs[run.id] = run
        for raw_app in snapshot.get("approvals", []):
            app_rec = ApprovalRecord.model_validate(raw_app)
            store.approvals[app_rec.id] = app_rec
        store.executed_idempotency_keys = set(snapshot.get("executed_idempotency_keys", []))
        return store


_DEFAULT_STORE = InMemoryAgentStore()


def get_agent_store() -> InMemoryAgentStore:
    return _DEFAULT_STORE
