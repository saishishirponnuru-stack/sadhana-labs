from __future__ import annotations

import ipaddress
import re
from datetime import UTC, datetime
from urllib.parse import urlparse
from uuid import uuid4

from pydantic import BaseModel, Field

_KNOWN_SKILLS: tuple[str, ...] = (
    "python",
    "typescript",
    "react",
    "fastapi",
    "postgresql",
    "sql",
    "docker",
    "kubernetes",
    "system design",
    "dsa",
    "graphs",
    "dynamic programming",
)


class ExtractedSkill(BaseModel):
    skill: str
    quote: str
    confidence: float = 0.9


class CompanyRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    name: str
    role_title: str
    jd_text: str
    source_url: str | None = None
    deadline: datetime | None = None
    extracted_skills: list[ExtractedSkill] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class GapItem(BaseModel):
    skill: str
    status: str
    quote: str
    demonstrated_score: float | None = None
    confidence: str


def validate_public_url(url: str) -> None:
    """SSRF guard: allow only public http/https URLs; block loopback, private, and link-local."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only http/https URLs with a valid hostname are permitted.")
    host = parsed.hostname.lower()
    if host in {"localhost", "metadata.google.internal"}:
        raise ValueError(f"Blocked internal host: {host}")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
        raise ValueError(f"Blocked non-public IP address: {ip}")


def extract_skills_with_quotes(jd_text: str) -> list[ExtractedSkill]:
    """Deterministic skill extraction returning verbatim source quotes from the JD."""
    sentences = re.split(r"(?<=[.!?\n])\s+", jd_text)
    found: dict[str, ExtractedSkill] = {}
    for sentence in sentences:
        lowered = sentence.lower()
        for skill in _KNOWN_SKILLS:
            if skill in lowered and skill not in found:
                found[skill] = ExtractedSkill(
                    skill=skill,
                    quote=sentence.strip()[:240],
                    confidence=0.95,
                )
    return list(found.values())


def compute_gap_report(
    company: CompanyRecord,
    demonstrated_scores: dict[str, float],
) -> list[GapItem]:
    items: list[GapItem] = []
    for ext in company.extracted_skills:
        score = demonstrated_scores.get(ext.skill)
        if score is None:
            status = "not_yet_assessed"
            confidence = "none"
        elif score >= 0.7:
            status = "meets_target"
            confidence = "demonstrated"
        else:
            status = "gap"
            confidence = "demonstrated"
        items.append(
            GapItem(
                skill=ext.skill,
                status=status,
                quote=ext.quote,
                demonstrated_score=score,
                confidence=confidence,
            )
        )
    return items
