from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.drill import MAX_DAILY_RUNS, SandboxResult, skill_slugs_for_tags
from app.domain.proficiency import calculate_evidence_weight
from app.domain.revision import RevisionRating, schedule_review


class DrillRepositoryError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class DrillRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_problems(self) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT slug, title, difficulty, tags
                FROM public.problems
                WHERE source = 'authored'
                ORDER BY
                    CASE difficulty
                        WHEN 'easy' THEN 1
                        WHEN 'medium' THEN 2
                        ELSE 3
                    END,
                    title
                """
            )
        )
        return [dict(row) for row in result.mappings().all()]

    async def get_problem(self, slug: str) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT
                    id, slug, title, difficulty, tags, prompt_md,
                    starter_code, tests -> 'visible' AS visible_tests
                FROM public.problems
                WHERE slug = :slug AND source = 'authored'
                """
            ),
            {"slug": slug},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def start_attempt(
        self,
        user_id: UUID,
        slug: str,
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                INSERT INTO public.drill_attempts (user_id, problem_id, code, language)
                SELECT :user_id, problem.id, starter.code, 'python'
                FROM public.problems AS problem
                CROSS JOIN LATERAL (
                    SELECT COALESCE(
                        problem.starter_code ->> 'python',
                        'def solve(data):' || chr(10) || '    return None'
                    ) AS code
                ) AS starter
                WHERE problem.slug = :slug AND problem.source = 'authored'
                RETURNING id, code, hints_used, solution_viewed
                """
            ),
            {"user_id": user_id, "slug": slug},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def reserve_execution(
        self,
        *,
        user_id: UUID,
        attempt_id: UUID,
        slug: str,
        code: str,
        timed: bool,
        complexity_claim: str | None,
        explanation: str | None,
        idempotency_key: str | None,
        request_hash: str | None,
    ) -> dict[str, Any]:
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(CAST(:user_id AS text)))"),
            {"user_id": str(user_id)},
        )
        if idempotency_key is not None:
            existing_result = await self.session.execute(
                text(
                    """
                    SELECT id, request_hash, status, verdict
                    FROM public.drill_attempts
                    WHERE user_id = :user_id AND idempotency_key = :idempotency_key
                    """
                ),
                {"user_id": user_id, "idempotency_key": idempotency_key},
            )
            existing = existing_result.mappings().one_or_none()
            if existing is not None:
                if existing["request_hash"] != request_hash:
                    raise DrillRepositoryError(
                        409,
                        "idempotency_conflict",
                        "This idempotency key was already used for a different submission.",
                    )
                if existing["status"] == "running":
                    raise DrillRepositoryError(
                        409,
                        "submission_in_progress",
                        "This submission is already being judged.",
                    )
                return {
                    "cached": True,
                    "attempt_id": existing["id"],
                    "status": existing["status"],
                    "verdict": existing["verdict"],
                }

        usage_result = await self.session.execute(
            text(
                """
                SELECT COALESCE(sum(execution_count), 0)::int
                FROM public.drill_attempts
                WHERE user_id = :user_id
                  AND started_at >= (
                      date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
                  )
                """
            ),
            {"user_id": user_id},
        )
        if usage_result.scalar_one() >= MAX_DAILY_RUNS:
            raise DrillRepositoryError(
                429,
                "daily_run_limit",
                "The daily code execution limit has been reached.",
            )

        attempt_result = await self.session.execute(
            text(
                """
                SELECT
                    attempt.id,
                    attempt.status,
                    attempt.judged,
                    attempt.hints_used,
                    attempt.solution_viewed,
                    problem.id AS problem_id,
                    problem.difficulty,
                    problem.tags,
                    problem.tests
                FROM public.drill_attempts AS attempt
                JOIN public.problems AS problem ON problem.id = attempt.problem_id
                WHERE attempt.id = :attempt_id
                  AND attempt.user_id = :user_id
                  AND problem.slug = :slug
                  AND problem.source = 'authored'
                FOR UPDATE OF attempt
                """
            ),
            {"attempt_id": attempt_id, "user_id": user_id, "slug": slug},
        )
        attempt = attempt_result.mappings().one_or_none()
        if attempt is None:
            raise DrillRepositoryError(404, "attempt_not_found", "The drill attempt was not found.")
        if attempt["status"] == "running":
            raise DrillRepositoryError(
                409,
                "attempt_in_progress",
                "This drill attempt already has an execution in progress.",
            )
        if attempt["judged"]:
            raise DrillRepositoryError(
                409,
                "attempt_already_judged",
                "Start a new attempt before running or submitting again.",
            )

        update_result = await self.session.execute(
            text(
                """
                UPDATE public.drill_attempts
                   SET code = :code,
                       status = 'running',
                       timed = :timed,
                       complexity_claim = :complexity_claim,
                       explanation = :explanation,
                       idempotency_key = :idempotency_key,
                       request_hash = :request_hash,
                       execution_count = execution_count + 1,
                       finished_at = NULL
                 WHERE id = :attempt_id AND user_id = :user_id
                RETURNING id
                """
            ),
            {
                "attempt_id": attempt_id,
                "user_id": user_id,
                "code": code,
                "timed": timed,
                "complexity_claim": complexity_claim,
                "explanation": explanation,
                "idempotency_key": idempotency_key,
                "request_hash": request_hash,
            },
        )
        if update_result.scalar_one_or_none() is None:
            raise DrillRepositoryError(404, "attempt_not_found", "The drill attempt was not found.")

        return {
            "cached": False,
            "attempt_id": attempt_id,
            "difficulty": attempt["difficulty"],
            "tags": list(attempt["tags"]),
            "hints_used": attempt["hints_used"],
            "solution_viewed": attempt["solution_viewed"],
            "problem_id": attempt["problem_id"],
            "tests": attempt["tests"],
        }

    async def finish_execution(
        self,
        *,
        user_id: UUID,
        attempt_id: UUID,
        verdict: SandboxResult,
        judged: bool,
    ) -> list[str]:
        status = "passed" if verdict.passed else "failed"
        result = await self.session.execute(
            text(
                """
                UPDATE public.drill_attempts AS attempt
                   SET status = :status,
                       judged = :judged,
                       verdict = CAST(:verdict AS jsonb),
                       finished_at = now(),
                       duration_s = CEIL(:duration_ms / 1000.0)::int
                  FROM public.problems AS problem
                 WHERE attempt.id = :attempt_id
                   AND attempt.user_id = :user_id
                   AND attempt.status = 'running'
                   AND problem.id = attempt.problem_id
                RETURNING
                    attempt.problem_id,
                    attempt.timed,
                    attempt.hints_used,
                    attempt.solution_viewed,
                    problem.difficulty,
                    problem.tags
                """
            ),
            {
                "attempt_id": attempt_id,
                "user_id": user_id,
                "status": status,
                "judged": judged,
                "verdict": verdict.model_dump_json(),
                "duration_ms": verdict.duration_ms,
            },
        )
        attempt = result.mappings().one_or_none()
        if attempt is None:
            raise DrillRepositoryError(
                409,
                "attempt_not_running",
                "The drill attempt is no longer available for completion.",
            )
        if not judged or not verdict.passed:
            return []

        skill_slugs = skill_slugs_for_tags(list(attempt["tags"]))
        skills_result = await self.session.execute(
            text(
                """
                SELECT id, slug
                FROM public.skills
                WHERE slug = ANY(CAST(:skill_slugs AS text[])) AND is_active
                """
            ),
            {"skill_slugs": skill_slugs},
        )
        skills = [dict(row) for row in skills_result.mappings().all()]
        if {skill["slug"] for skill in skills} != set(skill_slugs):
            raise RuntimeError("The authored drill skill taxonomy is incomplete.")

        created: list[str] = []
        for skill in skills:
            prior_result = await self.session.execute(
                text(
                    """
                    SELECT EXISTS (
                        SELECT 1
                        FROM public.skill_evidence
                        WHERE user_id = :user_id
                          AND skill_id = :skill_id
                          AND source = 'drill'
                          AND source_ref LIKE :source_prefix
                          AND created_at >= now() - interval '7 days'
                    )
                    """
                ),
                {
                    "user_id": user_id,
                    "skill_id": skill["id"],
                    "source_prefix": f"drill:{attempt['problem_id']}:%:{skill['slug']}",
                },
            )
            repeated = bool(prior_result.scalar_one())
            weight = calculate_evidence_weight(
                "drill",
                attempt["difficulty"],
                timed=attempt["timed"],
                hints_used=attempt["hints_used"],
                solution_viewed=attempt["solution_viewed"],
                repeated_within_7d=repeated,
            )
            source_ref = (
                f"drill:{attempt['problem_id']}:{attempt_id}:{skill['slug']}"
            )
            evidence_result = await self.session.execute(
                text(
                    """
                    INSERT INTO public.skill_evidence (
                        user_id, skill_id, source, score, weight, difficulty,
                        integrity_flags, source_ref, occurred_at, idempotency_key
                    )
                    VALUES (
                        :user_id, :skill_id, 'drill', 1, :weight, :difficulty,
                        CAST(:integrity_flags AS jsonb), :source_ref, now(),
                        :idempotency_key
                    )
                    ON CONFLICT (user_id, source, source_ref) DO NOTHING
                    RETURNING id
                    """
                ),
                {
                    "user_id": user_id,
                    "skill_id": skill["id"],
                    "weight": weight,
                    "difficulty": attempt["difficulty"],
                    "integrity_flags": json.dumps(
                        {
                            "timed": attempt["timed"],
                            "hints_used": attempt["hints_used"],
                            "solution_viewed": attempt["solution_viewed"],
                            "problem_id": str(attempt["problem_id"]),
                            "attempt_id": str(attempt_id),
                        }
                    ),
                    "source_ref": source_ref,
                    "idempotency_key": f"drill:{attempt_id}:{skill['slug']}",
                },
            )
            if evidence_result.scalar_one_or_none() is not None:
                created.append(skill["slug"])

        await self.session.execute(
            text(
                """
                INSERT INTO public.revision_cards (user_id, problem_id, fsrs_state, due_at)
                VALUES (:user_id, :problem_id, '{}'::jsonb, now())
                ON CONFLICT (user_id, problem_id) WHERE problem_id IS NOT NULL
                DO UPDATE SET updated_at = now()
                """
            ),
            {"user_id": user_id, "problem_id": attempt["problem_id"]},
        )
        await self.session.execute(
            text(
                """
                UPDATE public.drill_attempts
                   SET verdict = verdict || jsonb_build_object(
                       'evidence_skills', CAST(:skills AS jsonb)
                   )
                 WHERE id = :attempt_id AND user_id = :user_id
                """
            ),
            {
                "user_id": user_id,
                "attempt_id": attempt_id,
                "skills": json.dumps(created),
            },
        )
        return created

    async def fail_execution(self, user_id: UUID, attempt_id: UUID, code: str) -> None:
        await self.session.execute(
            text(
                """
                UPDATE public.drill_attempts
                   SET status = 'error',
                       verdict = jsonb_build_object('status', 'provider_error', 'code', :code),
                       idempotency_key = NULL,
                       request_hash = NULL,
                       finished_at = now()
                 WHERE id = :attempt_id AND user_id = :user_id AND status = 'running'
                """
            ),
            {"user_id": user_id, "attempt_id": attempt_id, "code": code},
        )

    async def reveal_hint(
        self,
        *,
        user_id: UUID,
        attempt_id: UUID,
        slug: str,
    ) -> dict[str, Any] | None:
        row_result = await self.session.execute(
            text(
                """
                SELECT attempt.id, attempt.hints_used, problem.hints
                FROM public.drill_attempts AS attempt
                JOIN public.problems AS problem ON problem.id = attempt.problem_id
                WHERE attempt.id = :attempt_id
                  AND attempt.user_id = :user_id
                  AND problem.slug = :slug
                  AND problem.source = 'authored'
                FOR UPDATE OF attempt
                """
            ),
            {"attempt_id": attempt_id, "user_id": user_id, "slug": slug},
        )
        row = row_result.mappings().one_or_none()
        if row is None:
            return None
        hints = list(row["hints"])
        next_index = row["hints_used"]
        if next_index >= len(hints):
            raise DrillRepositoryError(409, "no_more_hints", "No more hints are available.")
        await self.session.execute(
            text(
                """
                UPDATE public.drill_attempts
                   SET hints_used = hints_used + 1
                 WHERE id = :attempt_id AND user_id = :user_id
                """
            ),
            {"attempt_id": attempt_id, "user_id": user_id},
        )
        return {"index": next_index + 1, "hint": hints[next_index]}

    async def reveal_solution(
        self,
        *,
        user_id: UUID,
        attempt_id: UUID,
        slug: str,
    ) -> str | None:
        result = await self.session.execute(
            text(
                """
                SELECT problem.id, problem.solution_md, attempt.execution_count
                FROM public.drill_attempts AS attempt
                JOIN public.problems AS problem ON problem.id = attempt.problem_id
                WHERE attempt.id = :attempt_id
                  AND attempt.user_id = :user_id
                  AND problem.slug = :slug
                  AND problem.source = 'authored'
                FOR UPDATE OF attempt
                """
            ),
            {"attempt_id": attempt_id, "user_id": user_id, "slug": slug},
        )
        row = result.mappings().one_or_none()
        if row is None:
            return None
        if row["execution_count"] == 0:
            raise DrillRepositoryError(
                409,
                "solution_requires_attempt",
                "Run or submit your code before viewing the solution.",
            )
        await self.session.execute(
            text(
                """
                UPDATE public.drill_attempts
                   SET solution_viewed = true
                 WHERE id = :attempt_id AND user_id = :user_id
                """
            ),
            {"attempt_id": attempt_id, "user_id": user_id},
        )
        return str(row["solution_md"])

    async def list_due_revisions(self, user_id: UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT
                    card.id, card.problem_id, card.skill_id, card.due_at,
                    problem.slug AS problem_slug,
                    problem.title AS problem_title,
                    problem.difficulty,
                    skill.name AS skill_name
                FROM public.revision_cards AS card
                LEFT JOIN public.problems AS problem ON problem.id = card.problem_id
                LEFT JOIN public.skills AS skill ON skill.id = card.skill_id
                WHERE card.user_id = :user_id AND card.due_at <= now()
                ORDER BY card.due_at, card.id
                LIMIT 100
                """
            ),
            {"user_id": user_id},
        )
        return [dict(row) for row in result.mappings().all()]

    async def review_revision(
        self,
        *,
        user_id: UUID,
        card_id: UUID,
        rating: RevisionRating,
        reviewed_at: datetime | None = None,
    ) -> dict[str, Any] | None:
        now = reviewed_at or datetime.now(UTC)
        card_result = await self.session.execute(
            text(
                """
                SELECT fsrs_state
                FROM public.revision_cards
                WHERE id = :card_id AND user_id = :user_id
                FOR UPDATE
                """
            ),
            {"card_id": card_id, "user_id": user_id},
        )
        card_state = card_result.scalar_one_or_none()
        if card_state is None:
            return None
        revision = schedule_review(card_state, rating, reviewed_at=now)
        await self.session.execute(
            text(
                """
                UPDATE public.revision_cards
                   SET fsrs_state = CAST(:fsrs_state AS jsonb),
                       due_at = :due_at,
                       updated_at = now()
                 WHERE id = :card_id AND user_id = :user_id
                """
            ),
            {
                "card_id": card_id,
                "user_id": user_id,
                "fsrs_state": json.dumps(revision.card_state),
                "due_at": revision.due_at,
            },
        )
        await self.session.execute(
            text(
                """
                INSERT INTO public.revision_reviews (user_id, card_id, rating, reviewed_at)
                VALUES (:user_id, :card_id, :rating, :reviewed_at)
                """
            ),
            {
                "user_id": user_id,
                "card_id": card_id,
                "rating": rating,
                "reviewed_at": revision.reviewed_at,
            },
        )
        return {
            "card_id": card_id,
            "rating": rating,
            "reviewed_at": revision.reviewed_at,
            "due_at": revision.due_at,
        }
