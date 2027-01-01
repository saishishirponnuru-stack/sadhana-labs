import pytest
from pydantic import ValidationError

from app.domain.drill import (
    MAX_SOURCE_BYTES,
    SandboxResult,
    parse_test_suite,
    request_digest,
    skill_slugs_for_tags,
    validate_source,
)


def test_source_validation_enforces_utf8_size_and_rejects_secret_patterns() -> None:
    validate_source("def solve(data):\n    return 'safe'")
    with pytest.raises(ValueError, match="64 KB"):
        validate_source("a" * (MAX_SOURCE_BYTES + 1))
    with pytest.raises(ValueError, match="credentials"):
        validate_source("token = 'ghp_" + "a" * 36 + "'")
    with pytest.raises(ValueError, match="64 KB"):
        validate_source("é" * (MAX_SOURCE_BYTES // 2 + 1))


def test_problem_metadata_requires_both_visible_and_hidden_cases() -> None:
    suite = parse_test_suite(
        {
            "visible": [{"input": [1], "expected": 1}],
            "hidden": [{"input": [], "expected": 0}],
        }
    )
    assert len(suite.visible + suite.hidden) == 2
    with pytest.raises(ValueError, match="invalid test metadata"):
        parse_test_suite({"visible": [{"input": [], "expected": 0}], "hidden": []})


def test_judge_result_rejects_inconsistent_or_invalid_verdicts() -> None:
    with pytest.raises(ValidationError):
        SandboxResult(
            status="passed",
            passed=True,
            passed_count=1,
            total=2,
            output="",
            cases=[],
            duration_ms=1,
        )
    with pytest.raises(ValidationError):
        SandboxResult(
            status="passed",
            passed=False,
            passed_count=0,
            total=1,
            output="",
            cases=[],
            duration_ms=1,
        )


def test_drill_skills_are_mapped_only_to_supported_taxonomy_entries() -> None:
    assert skill_slugs_for_tags(["arrays", "two-pointers", "strings"]) == [
        "dsa-arrays-hashing",
        "dsa-problem-solving",
        "dsa-two-pointers",
    ]


def test_idempotency_digest_is_order_independent_and_body_sensitive() -> None:
    first = request_digest(
        problem_id="problem:attempt",
        code="def solve(data): return 1",
        timed=False,
        complexity_claim=None,
        explanation=None,
    )
    reordered = request_digest(
        explanation=None,
        complexity_claim=None,
        timed=False,
        code="def solve(data): return 1",
        problem_id="problem:attempt",
    )
    changed = request_digest(
        problem_id="problem:attempt",
        code="def solve(data): return 2",
        timed=False,
        complexity_claim=None,
        explanation=None,
    )
    assert first == reordered
    assert first != changed
