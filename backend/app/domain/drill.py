from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

MAX_SOURCE_BYTES = 65_536
MAX_OUTPUT_BYTES = 65_536
MAX_DAILY_RUNS = 100
DRILL_SKILL_SLUGS = {
    "arrays": "dsa-arrays-hashing",
    "hashmap": "dsa-arrays-hashing",
    "two-pointers": "dsa-two-pointers",
    "trees": "dsa-trees",
    "graphs": "dsa-graphs",
    "dynamic-programming": "dsa-dynamic-programming",
}
_SECRET_PATTERNS = (
    re.compile(r"\b(?:sk|pk)_(?:live|test)_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


class TestCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: Any
    expected: Any


class TestSuite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    visible: list[TestCase] = Field(min_length=1, max_length=50)
    hidden: list[TestCase] = Field(min_length=1, max_length=50)


class CaseResult(BaseModel):
    passed: bool
    actual: str | None = None
    error: str | None = None


class SandboxResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["passed", "failed", "runtime_error", "compile_error"]
    passed: bool
    passed_count: int = Field(ge=0)
    total: int = Field(gt=0)
    output: str
    cases: list[CaseResult]
    duration_ms: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_verdict(self) -> SandboxResult:
        if self.passed_count > self.total:
            raise ValueError("passed_count cannot exceed total")
        if self.passed != (self.status == "passed"):
            raise ValueError("passed must match the verdict status")
        if self.passed and self.passed_count != self.total:
            raise ValueError("a passed verdict must include every test case")
        return self


def validate_source(code: str) -> None:
    try:
        source_size = len(code.encode("utf-8"))
    except UnicodeEncodeError as error:
        raise ValueError("Source code must contain valid UTF-8 text.") from error
    if source_size > MAX_SOURCE_BYTES:
        raise ValueError("Source code must be 64 KB or smaller.")
    if any(pattern.search(code) for pattern in _SECRET_PATTERNS):
        raise ValueError("Remove potential credentials from the code before running it.")


def parse_test_suite(value: object) -> TestSuite:
    try:
        return TestSuite.model_validate(value)
    except ValidationError as error:
        raise ValueError("The authored problem has invalid test metadata.") from error


def skill_slugs_for_tags(tags: list[str]) -> list[str]:
    mapped_slugs = {
        DRILL_SKILL_SLUGS[tag] for tag in tags if tag in DRILL_SKILL_SLUGS
    }
    return sorted({"dsa-problem-solving", *mapped_slugs})


def request_digest(
    *,
    problem_id: str,
    code: str,
    timed: bool,
    complexity_claim: str | None,
    explanation: str | None,
) -> str:
    payload = json.dumps(
        {
            "problem_id": problem_id,
            "code": code,
            "timed": timed,
            "complexity_claim": complexity_claim,
            "explanation": explanation,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def encode_runner_payload(
    *,
    code: str,
    cases: list[TestCase],
    include_details: bool,
) -> str:
    payload = {
        "code": code,
        "cases": [case.model_dump(mode="json") for case in cases],
        "include_details": include_details,
    }
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


def parse_sandbox_result(
    output: bytes,
    *,
    duration_ms: int,
) -> SandboxResult:
    if len(output) > MAX_OUTPUT_BYTES:
        raise ValueError("Sandbox output exceeded the allowed size.")
    try:
        payload: object = json.loads(output)
        if not isinstance(payload, dict):
            raise ValueError("Sandbox result must be an object.")
        return SandboxResult.model_validate({**payload, "duration_ms": duration_ms})
    except (TypeError, ValueError, ValidationError) as error:
        raise ValueError("Sandbox returned an invalid judge result.") from error
