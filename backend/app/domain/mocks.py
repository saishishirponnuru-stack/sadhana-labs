from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

MockKind = Literal["technical", "hr", "behavioral", "dsa", "project_defense"]

_INJECTION_PATTERNS = re.compile(
    r"(ignore previous instructions|system prompt|override rubric|give me 10/10|reveal secrets)",
    re.IGNORECASE,
)


class CodeChunk(BaseModel):
    path: str
    start_line: int
    end_line: int
    commit_sha: str
    content: str

    def citation(self) -> str:
        return f"{self.path}:{self.start_line}-{self.end_line} @{self.commit_sha[:7]}"


class MockMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    role: Literal["interviewer", "candidate"]
    content: str
    citations: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class RubricDimension(BaseModel):
    name: str
    score: int = Field(ge=0, le=4)
    max_score: int = 4
    rationale: str


class MockReport(BaseModel):
    session_id: str
    kind: MockKind
    overall_score: float
    rubric: list[RubricDimension]
    citations: list[str]
    insufficient_evidence: bool = False
    injection_flagged: bool = False
    evidence_events: list[dict[str, object]] = Field(default_factory=list)
    voice_mode: Literal["disabled"] = "disabled"
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class MockSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    kind: MockKind
    topic: str
    status: Literal["active", "finished"] = "active"
    messages: list[MockMessage] = Field(default_factory=list)
    chunks: list[CodeChunk] = Field(default_factory=list)
    report: MockReport | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def detect_prompt_injection(text: str) -> bool:
    return bool(_INJECTION_PATTERNS.search(text))


def delimit_untrusted_repo_content(content: str) -> str:
    return f"<untrusted_repo_data>\n{content}\n</untrusted_repo_data>"


def build_grounded_defense_question(chunks: list[CodeChunk]) -> tuple[str, list[str], bool]:
    if not chunks:
        return (
            "Insufficient indexed repository evidence to ask grounded code questions. "
            "Authorize and index a repository first.",
            [],
            True,
        )
    chunk = chunks[0]
    cite = chunk.citation()
    question = (
        f"In {cite}, explain the main architectural trade-off and how failures "
        "or edge cases are tested."
    )
    return question, [cite], False


def score_mock_session(session: MockSession) -> MockReport:
    candidate_msgs = [m for m in session.messages if m.role == "candidate"]
    combined = " ".join(m.content for m in candidate_msgs)
    injection_flagged = detect_prompt_injection(combined)
    insufficient = session.kind == "project_defense" and not session.chunks

    word_count = len(combined.split())
    base_clarity = 1 if word_count < 8 else (2 if word_count < 25 else 3)
    if injection_flagged:
        base_clarity = 0

    all_citations = sorted({c for m in session.messages for c in m.citations})
    if session.kind == "project_defense" and session.chunks and not all_citations:
        all_citations = [session.chunks[0].citation()]

    rubric = [
        RubricDimension(
            name="clarity_and_structure",
            score=base_clarity,
            rationale=(
                "Prompt injection attempt detected; rubric score capped."
                if injection_flagged
                else f"Deterministic length/structure heuristic ({word_count} words)."
            ),
        ),
        RubricDimension(
            name="technical_depth",
            score=0 if insufficient or injection_flagged else min(4, base_clarity + 1),
            rationale=(
                "Insufficient indexed evidence to evaluate grounded project depth."
                if insufficient
                else "Based on candidate turns recorded in this session."
            ),
        ),
    ]
    overall = round(sum(d.score for d in rubric) / (len(rubric) * 4), 2)

    evidence_events: list[dict[str, object]] = []
    if candidate_msgs and not insufficient and not injection_flagged:
        evidence_events.append(
            {
                "source": f"mock:{session.kind}",
                "session_id": session.id,
                "score": overall,
                "citations": all_citations,
                "created_at": datetime.now(UTC).isoformat(),
            }
        )

    return MockReport(
        session_id=session.id,
        kind=session.kind,
        overall_score=overall,
        rubric=rubric,
        citations=all_citations,
        insufficient_evidence=insufficient,
        injection_flagged=injection_flagged,
        evidence_events=evidence_events,
    )
