from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Protocol

import httpx

from app.domain.leetcode import AcceptedSubmission, DailyChallenge, validate_username

_GRAPHQL_URL = "https://leetcode.com/graphql"
_RECENT_ACCEPTED_QUERY = """
query RecentAccepted($username: String!, $limit: Int!) {
  matchedUser(username: $username) { username }
  recentAcSubmissionList(username: $username, limit: $limit) {
    id title titleSlug timestamp statusDisplay
  }
}
"""
_DAILY_CHALLENGE_QUERY = """
query DailyChallenge {
  activeDailyCodingChallengeQuestion {
    date
    link
    question { title titleSlug difficulty }
  }
}
"""


def _difficulty_query(title_slugs: list[str]) -> tuple[str, dict[str, object]]:
    variables: dict[str, object] = {}
    fields: list[str] = []
    for index, title_slug in enumerate(dict.fromkeys(title_slugs)):
        variable = f"slug{index}"
        variables[variable] = title_slug
        fields.append(f"q{index}: question(titleSlug: ${variable}) {{ difficulty }}")
    declarations = ", ".join(f"$slug{index}: String!" for index in range(len(fields)))
    return f"query ProblemDifficulties({declarations}) {{ {' '.join(fields)} }}", variables


class LeetCodeProviderError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class LeetCodeProvider(Protocol):
    async def recent_accepted(
        self,
        username: str,
        *,
        limit: int = 50,
    ) -> list[AcceptedSubmission]: ...

    async def daily_challenge(self) -> DailyChallenge: ...


class LeetCodePublicProvider:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    async def _query(
        self,
        query: str,
        variables: dict[str, object] | None = None,
    ) -> dict[str, object]:
        try:
            async with httpx.AsyncClient(
                timeout=5.0,
                follow_redirects=False,
                transport=self._transport,
            ) as client:
                async with client.stream(
                    "POST",
                    _GRAPHQL_URL,
                    json={"query": query, "variables": variables or {}},
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                        "User-Agent": "SadhanaLabs/0.1",
                    },
                ) as response:
                    if response.status_code == 429:
                        raise LeetCodeProviderError(
                            "provider_rate_limited",
                            "LeetCode is rate limiting public metadata requests.",
                            429,
                        )
                    if response.status_code >= 500:
                        raise LeetCodeProviderError(
                            "provider_unavailable",
                            "LeetCode metadata is temporarily unavailable.",
                        )
                    if response.status_code >= 400:
                        raise LeetCodeProviderError(
                            "provider_rejected",
                            "LeetCode rejected the public metadata request.",
                        )
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=64 * 1024):
                        if len(body) + len(chunk) > 1_000_000:
                            raise LeetCodeProviderError(
                                "provider_response_too_large",
                                "LeetCode metadata exceeded the allowed response size.",
                            )
                        body.extend(chunk)
        except httpx.TimeoutException as error:
            raise LeetCodeProviderError(
                "provider_timeout",
                "LeetCode did not respond before the request timed out.",
                504,
            ) from error
        except httpx.RequestError as error:
            raise LeetCodeProviderError(
                "provider_unavailable",
                "LeetCode metadata is temporarily unavailable.",
            ) from error

        try:
            payload: object = json.loads(body)
        except (UnicodeDecodeError, ValueError) as error:
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode returned a response that was not JSON.",
            ) from error
        if not isinstance(payload, dict) or payload.get("errors"):
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode returned an unexpected metadata response.",
            )
        data = payload.get("data")
        if not isinstance(data, dict):
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode returned an unexpected metadata response.",
            )
        return data

    async def recent_accepted(
        self,
        username: str,
        *,
        limit: int = 50,
    ) -> list[AcceptedSubmission]:
        normalized = validate_username(username)
        data = await self._query(
            _RECENT_ACCEPTED_QUERY,
            {"username": normalized, "limit": min(max(limit, 1), 50)},
        )
        matched_user = data.get("matchedUser")
        matched_username = matched_user.get("username") if isinstance(matched_user, dict) else None
        if (
            not isinstance(matched_username, str)
            or matched_username.casefold() != normalized.casefold()
        ):
            raise LeetCodeProviderError(
                "username_not_found",
                "That LeetCode username could not be verified.",
                404,
            )
        rows = data.get("recentAcSubmissionList")
        if not isinstance(rows, list):
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode returned an unexpected submissions response.",
            )

        accepted_rows: list[tuple[dict[str, object], int]] = []
        try:
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError("Submission metadata must be an object.")
                if row.get("statusDisplay") != "Accepted":
                    continue
                timestamp_value = row.get("timestamp")
                if not isinstance(timestamp_value, (str, int)):
                    raise ValueError("Submission timestamp is malformed.")
                accepted_rows.append((row, int(timestamp_value)))
        except (KeyError, TypeError, ValueError) as error:
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode returned malformed submission metadata; nothing was imported.",
            ) from error

        try:
            title_slugs = [str(row["titleSlug"]) for row, _ in accepted_rows]
            difficulty_query, difficulty_variables = _difficulty_query(title_slugs)
            difficulty_data = (
                await self._query(difficulty_query, difficulty_variables)
                if difficulty_variables
                else {}
            )
            difficulties: dict[str, str] = {}
            for index, title_slug in enumerate(dict.fromkeys(title_slugs)):
                problem = difficulty_data.get(f"q{index}")
                if not isinstance(problem, dict):
                    raise ValueError("Problem difficulty is missing.")
                difficulty = problem.get("difficulty")
                if not isinstance(difficulty, str):
                    raise ValueError("Problem difficulty is malformed.")
                difficulties[title_slug] = difficulty.lower()

            submissions = [
                AcceptedSubmission(
                    submission_id=str(row["id"]),
                    title_slug=str(row["titleSlug"]),
                    title=str(row["title"]),
                    difficulty=difficulties[str(row["titleSlug"])],
                    accepted_at=datetime.fromtimestamp(
                        timestamp,
                        tz=UTC,
                    ),
                )
                for row, timestamp in accepted_rows
            ]
        except (KeyError, OSError, OverflowError, TypeError, ValueError) as error:
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode returned incomplete submission metadata; nothing was imported.",
            ) from error
        return submissions

    async def daily_challenge(self) -> DailyChallenge:
        data = await self._query(_DAILY_CHALLENGE_QUERY)
        challenge = data.get("activeDailyCodingChallengeQuestion")
        if not isinstance(challenge, dict):
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode did not return daily challenge metadata.",
            )
        question = challenge.get("question")
        if not isinstance(question, dict):
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode returned incomplete daily challenge metadata.",
            )
        try:
            difficulty = question["difficulty"]
            if not isinstance(difficulty, str):
                raise ValueError("Challenge difficulty is malformed.")
            return DailyChallenge(
                challenge_date=challenge["date"],
                title_slug=question["titleSlug"],
                title=question["title"],
                difficulty=difficulty.lower(),
                link=f"https://leetcode.com/problems/{question['titleSlug']}/",
            )
        except (KeyError, TypeError, ValueError) as error:
            raise LeetCodeProviderError(
                "provider_schema_changed",
                "LeetCode returned invalid daily challenge metadata.",
            ) from error
