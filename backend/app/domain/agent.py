from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

STATE_VERSION = 1

SpecialistName = Literal[
    "career_intelligence",
    "dsa_coach",
    "interviewer",
    "project_defense",
    "learning_planner",
    "company_intelligence",
]


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    INTERRUPTED = "interrupted"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class AgentRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    thread_id: str | None = Field(default=None, max_length=200)
    requested_action: Literal[
        "auto",
        "plan_update",
        "dsa_hint",
        "mock_interview",
        "project_defense",
        "company_gap",
        "career_summary",
    ] = "auto"
    requires_approval: bool = False
    model_tier: Literal["default", "quality"] = "default"
    # Optional IDs/refs only — never raw untrusted blobs stored in checkpoint state.
    target_role_id: str | None = None
    company_id: str | None = None
    repo_id: str | None = None
    problem_id: str | None = None


class SpecialistInput(BaseModel):
    specialist: SpecialistName
    user_id: str
    prompt: str
    state_version: int = STATE_VERSION
    refs: dict[str, str] = Field(default_factory=dict)
    idempotency_key: str


class SpecialistOutput(BaseModel):
    specialist: SpecialistName
    summary: str
    recommendations: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    requires_approval: bool = False
    approval_payload: dict[str, Any] | None = None
    used_llm: bool = False
    degraded: bool = False
    degradation_reason: str | None = None
    prompt_version: str = "v1"


class AgentState(BaseModel):
    """Versioned typed state holding IDs/refs only — no large raw content or secrets."""

    state_version: int = STATE_VERSION
    thread_id: str
    user_id: str
    status: RunStatus = RunStatus.RUNNING
    routed_specialist: SpecialistName | None = None
    requested_action: str = "auto"
    refs: dict[str, str] = Field(default_factory=dict)
    pending_approval_id: str | None = None
    approval_decision: Literal["approved", "rejected"] | None = None
    executed_steps: list[str] = Field(default_factory=list)
    llm_calls: int = 0
    degraded: bool = False
    degradation_reason: str | None = None
    output_summary: str | None = None
    recommendations: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


_ROUTING_KEYWORDS: tuple[tuple[SpecialistName, tuple[str, ...]], ...] = (
    (
        "project_defense",
        ("defense", "defend", "repo", "repository", "architecture", "commit", "codebase"),
    ),
    (
        "company_intelligence",
        ("company", "jd", "job description", "gap", "requirement", "role fit"),
    ),
    ("interviewer", ("mock", "interview", "hr", "behavioral", "system design")),
    (
        "dsa_coach",
        ("dsa", "leetcode", "algorithm", "dp", "graph", "tree", "hint", "drill", "revision"),
    ),
    ("learning_planner", ("plan", "schedule", "today", "weekly", "study", "roadmap", "deadline")),
    (
        "career_intelligence",
        ("career", "readiness", "resume", "target role", "progress", "portfolio"),
    ),
)

_ACTION_TO_SPECIALIST: dict[str, SpecialistName] = {
    "plan_update": "learning_planner",
    "dsa_hint": "dsa_coach",
    "mock_interview": "interviewer",
    "project_defense": "project_defense",
    "company_gap": "company_intelligence",
    "career_summary": "career_intelligence",
}

_APPROVAL_REQUIRED_PATTERNS = re.compile(
    r"\b(rewrite|replace|delete|overwrite|update my plan|change schedule|reset|apply plan)\b",
    re.IGNORECASE,
)


def route_deterministic(prompt: str, requested_action: str = "auto") -> SpecialistName:
    """Deterministic-first router. Never invokes an LLM to choose a specialist."""
    if requested_action in _ACTION_TO_SPECIALIST:
        return _ACTION_TO_SPECIALIST[requested_action]
    lowered = prompt.lower()
    best_specialist: SpecialistName = "career_intelligence"
    best_score = 0
    for specialist, keywords in _ROUTING_KEYWORDS:
        score = sum(1 for kw in keywords if kw in lowered)
        if score > best_score:
            best_score = score
            best_specialist = specialist
    return best_specialist


def needs_human_approval(prompt: str, explicit_flag: bool, specialist: SpecialistName) -> bool:
    if explicit_flag:
        return True
    if _APPROVAL_REQUIRED_PATTERNS.search(prompt):
        return True
    if specialist == "learning_planner" and "update" in prompt.lower():
        return True
    return False


def make_idempotency_key(thread_id: str, step: str, payload: dict[str, Any]) -> str:
    raw = json.dumps({"thread_id": thread_id, "step": step, "payload": payload}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def run_deterministic_specialist(spec_input: SpecialistInput) -> SpecialistOutput:
    """Deterministic core for every specialist — used directly or as graceful fallback."""
    sp = spec_input.specialist
    prompt = spec_input.prompt
    if sp == "dsa_coach":
        return SpecialistOutput(
            specialist=sp,
            summary="Deterministic DSA coaching guidance (hint ladder level 1; no full solution).",
            recommendations=[
                "State the input constraints and target time/space complexity before coding.",
                "Identify the core invariant (two pointers, window, DP state, or BFS/DFS).",
                "Test edge cases: empty input, single element, duplicates, and boundary values.",
            ],
            prompt_version="dsa_coach_v1",
        )
    if sp == "learning_planner":
        needs_app = needs_human_approval(prompt, False, sp)
        return SpecialistOutput(
            specialist=sp,
            summary=(
                "Deterministic plan suggestion based on your current evidence and due revisions."
            ),
            recommendations=[
                "Complete due FSRS revision cards first to preserve retention.",
                "Prioritize one weak demonstrated skill over already-strong areas.",
                "Reserve one block for your nearest target-role deadline.",
            ],
            requires_approval=needs_app,
            approval_payload=(
                {
                    "action": "update_learning_plan",
                    "summary": "Apply proposed deterministic plan updates.",
                }
                if needs_app
                else None
            ),
            prompt_version="learning_planner_v1",
        )
    if sp == "project_defense":
        return SpecialistOutput(
            specialist=sp,
            summary=(
                "Insufficient indexed repository evidence in this deterministic check; "
                "authorize and index a repo first for cited defense questions."
            ),
            recommendations=[
                "Select an authorized repository in Projects and run indexing.",
                "Prepare architecture trade-offs and tests with path:line @sha citations.",
            ],
            prompt_version="project_defense_v1",
        )
    if sp == "company_intelligence":
        return SpecialistOutput(
            specialist=sp,
            summary=(
                "Deterministic company-gap checklist ready. Ingest a job description "
                "with explicit quotes to map gaps against demonstrated skills."
            ),
            recommendations=[
                "Paste a JD or authorized URL on the Companies page for quoted skill extraction.",
                "Compare required skills against demonstrated evidence, not self-reported claims.",
            ],
            prompt_version="company_intelligence_v1",
        )
    if sp == "interviewer":
        return SpecialistOutput(
            specialist=sp,
            summary=(
                "Deterministic mock interview briefing ready "
                "(text-first rubric; voice mode disabled)."
            ),
            recommendations=[
                "Choose a mock type: technical, HR, behavioral, DSA, or project defense.",
                "Structure answers: context, constraint, decision, trade-off, and result.",
            ],
            prompt_version="interviewer_v1",
        )
    return SpecialistOutput(
        specialist="career_intelligence",
        summary=(
            "Deterministic career readiness summary from recorded evidence only. "
            "Self-reported claims remain separate."
        ),
        recommendations=[
            "Skills without judged evidence remain 'Not yet assessed' rather than zero.",
            "Complete judged DSA drills, mocks, or defense sessions to build evidence.",
        ],
        prompt_version="career_intelligence_v1",
    )


class QuotaStatus(BaseModel):
    allowed: bool
    model_name: str
    used_today: int
    daily_budget: int
    reason: str | None = None


def check_daily_budget(
    used_today: int,
    daily_budget: int,
    model_name: str,
    llm_calls_in_run: int,
    max_calls_per_run: int,
) -> QuotaStatus:
    if llm_calls_in_run >= max_calls_per_run:
        return QuotaStatus(
            allowed=False,
            model_name=model_name,
            used_today=used_today,
            daily_budget=daily_budget,
            reason=(
                f"Per-run LLM call cap reached ({max_calls_per_run}). "
                "Degraded to deterministic response."
            ),
        )
    if used_today >= daily_budget:
        return QuotaStatus(
            allowed=False,
            model_name=model_name,
            used_today=used_today,
            daily_budget=daily_budget,
            reason=(
                f"Daily LLM budget reached for {model_name} "
                f"({used_today}/{daily_budget}). "
                "Degraded to deterministic response (429 fallback)."
            ),
        )
    return QuotaStatus(
        allowed=True,
        model_name=model_name,
        used_today=used_today,
        daily_budget=daily_budget,
    )


def default_approval_expiry(hours: int = 24) -> datetime:
    return datetime.now(UTC) + timedelta(hours=hours)


def new_thread_id(prefix: str = "run") -> str:
    return f"{prefix}-{uuid4().hex[:16]}"
