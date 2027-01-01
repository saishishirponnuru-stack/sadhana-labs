from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest

from app.domain.leetcode import (
    AcceptedSubmission,
    calculate_current_streak,
    evidence_weight,
    parse_manual_import,
    validate_username,
)
from app.providers.leetcode import LeetCodeProviderError, LeetCodePublicProvider


def test_username_validation_rejects_url_and_whitespace_payloads() -> None:
    assert validate_username("  practice_user ") == "practice_user"
    with pytest.raises(ValueError):
        validate_username("https://example.invalid/?u=someone")


def test_import_requires_explicit_confirmation_and_parses_csv_metadata() -> None:
    accepted_at = datetime.now(UTC) - timedelta(days=1)
    row = {
        "submission_id": "123",
        "title_slug": "two-sum",
        "title": "Two Sum",
        "difficulty": "easy",
        "accepted_at": accepted_at.isoformat(),
        "confirmed": True,
    }
    parsed = parse_manual_import(json.dumps([row]), "json")
    assert parsed[0].accepted_at == accepted_at

    csv_content = (
        "submission_id,title_slug,title,difficulty,accepted_at,confirmed\n"
        f"124,valid-parentheses,Valid Parentheses,medium,{accepted_at.isoformat()},true\n"
    )
    assert parse_manual_import(csv_content, "csv")[0].submission_id == "124"
    with pytest.raises(ValueError, match="explicitly confirmed"):
        parse_manual_import(
            json.dumps([{**row, "confirmed": False}]),
            "json",
        )
    with pytest.raises(ValueError, match="between 1 and 100"):
        parse_manual_import(json.dumps([row] * 101), "json")


def test_submission_metadata_requires_aware_timestamp_and_safe_slug() -> None:
    with pytest.raises(ValueError):
        AcceptedSubmission(
            submission_id="123",
            title_slug="../problem",
            title="not a valid slug",
            difficulty="easy",
            accepted_at=datetime(2027, 1, 1),
        )
    with pytest.raises(ValueError):
        AcceptedSubmission(
            submission_id="124",
            title_slug="two-sum",
            title="Two Sum",
            difficulty="easy",
            accepted_at=datetime.now(UTC) + timedelta(days=1),
        )


def test_repeat_penalty_and_local_timezone_streak_are_deterministic() -> None:
    assert evidence_weight("leetcode_sync", "hard", repeated_within_7d=True) == pytest.approx(0.252)
    timestamps = [
        datetime(2027, 1, 1, 20, tzinfo=UTC),
        datetime(2027, 1, 2, 20, tzinfo=UTC),
        datetime(2027, 1, 3, 20, tzinfo=UTC),
    ]
    assert calculate_current_streak(timestamps, "Asia/Kolkata", today=date(2027, 1, 4)) == 3


def test_public_provider_extracts_only_accepted_metadata_and_difficulty() -> None:
    async def run() -> None:
        queries: list[str] = []
        timestamp = str(int((datetime.now(UTC) - timedelta(days=1)).timestamp()))

        async def responder(request: httpx.Request) -> httpx.Response:
            payload = json.loads(await request.aread())
            query = payload["query"]
            queries.append(query)
            if "RecentAccepted" in query:
                return httpx.Response(
                    200,
                    json={
                        "data": {
                            "matchedUser": {"username": "practice_user"},
                            "recentAcSubmissionList": [
                                {
                                    "id": "123",
                                    "title": "Two Sum",
                                    "titleSlug": "two-sum",
                                    "timestamp": timestamp,
                                    "statusDisplay": "Accepted",
                                },
                                {
                                    "id": "124",
                                    "title": "Other",
                                    "titleSlug": "other",
                                    "timestamp": timestamp,
                                    "statusDisplay": "Wrong Answer",
                                },
                            ],
                        }
                    },
                )
            return httpx.Response(200, json={"data": {"q0": {"difficulty": "EASY"}}})

        submissions = await LeetCodePublicProvider(
            httpx.MockTransport(responder)
        ).recent_accepted("practice_user")
        assert len(submissions) == 1
        assert submissions[0].submission_id == "123"
        assert submissions[0].difficulty == "easy"
        assert len(queries) == 2
        assert all(
            "content" not in query.lower()
            and "solution" not in query.lower()
            for query in queries
        )

    asyncio.run(run())


def test_provider_timeout_and_schema_failure_are_explicit() -> None:
    async def run() -> None:
        async def timeout(_: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out")

        with pytest.raises(LeetCodeProviderError) as timeout_error:
            await LeetCodePublicProvider(
                httpx.MockTransport(timeout)
            ).recent_accepted("practice_user")
        assert timeout_error.value.code == "provider_timeout"

        async def html(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text="<html>temporary block</html>")

        with pytest.raises(LeetCodeProviderError) as schema_error:
            await LeetCodePublicProvider(httpx.MockTransport(html)).daily_challenge()
        assert schema_error.value.code == "provider_schema_changed"

        async def oversized(_: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b" " * 1_000_001)

        with pytest.raises(LeetCodeProviderError) as size_error:
            await LeetCodePublicProvider(
                httpx.MockTransport(oversized)
            ).daily_challenge()
        assert size_error.value.code == "provider_response_too_large"

    asyncio.run(run())


def test_daily_query_does_not_request_problem_statement_or_editorial() -> None:
    async def run() -> None:
        async def responder(request: httpx.Request) -> httpx.Response:
            payload = json.loads(await request.aread())
            query = payload["query"].lower()
            assert "content" not in query
            assert "solution" not in query
            assert "editorial" not in query
            return httpx.Response(
                200,
                json={
                    "data": {
                        "activeDailyCodingChallengeQuestion": {
                            "date": "2027-01-01",
                            "link": "/problems/example/",
                            "question": {
                                "title": "Example",
                                "titleSlug": "example",
                                "difficulty": "MEDIUM",
                            },
                        }
                    }
                },
            )

        challenge = await LeetCodePublicProvider(
            httpx.MockTransport(responder)
        ).daily_challenge()
        assert challenge.title == "Example"
        assert challenge.link == "https://leetcode.com/problems/example/"

    asyncio.run(run())


def test_provider_rejects_out_of_range_timestamp() -> None:
    async def run() -> None:
        async def responder(request: httpx.Request) -> httpx.Response:
            payload = json.loads(await request.aread())
            if "RecentAccepted" in payload["query"]:
                return httpx.Response(
                    200,
                    json={
                        "data": {
                            "matchedUser": {"username": "practice_user"},
                            "recentAcSubmissionList": [
                                {
                                    "id": "123",
                                    "title": "Two Sum",
                                    "titleSlug": "two-sum",
                                    "timestamp": str(10**30),
                                    "statusDisplay": "Accepted",
                                }
                            ],
                        }
                    },
                )
            return httpx.Response(200, json={"data": {"q0": {"difficulty": "EASY"}}})

        with pytest.raises(LeetCodeProviderError) as error:
            await LeetCodePublicProvider(
                httpx.MockTransport(responder)
            ).recent_accepted("practice_user")
        assert error.value.code == "provider_schema_changed"

    asyncio.run(run())
