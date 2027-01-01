from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.leetcode import (
    AcceptedSubmission,
    DailyChallenge,
    calculate_streak_from_days,
    evidence_weight,
)
from app.domain.planner import DailyPlan, PlannedItem


class EvidenceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_profile(self, user_id: UUID) -> dict[str, Any] | None:
        await self.session.execute(
            text(
                """
                INSERT INTO public.profiles (user_id)
                VALUES (:user_id)
                ON CONFLICT (user_id) DO NOTHING
                """
            ),
            {"user_id": user_id},
        )
        result = await self.session.execute(
            text(
                """
                SELECT
                    user_id,
                    display_name,
                    timezone,
                    target_graduation_year,
                    onboarding_step,
                    settings,
                    created_at,
                    updated_at
                FROM public.profiles
                WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def update_profile(
        self,
        user_id: UUID,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        allowed_columns = {
            "display_name": "display_name",
            "timezone": "timezone",
            "target_graduation_year": "target_graduation_year",
        }
        assignments: list[str] = []
        parameters: dict[str, Any] = {"user_id": user_id}
        for field, column in allowed_columns.items():
            if field in updates:
                assignments.append(f"{column} = :{field}")
                parameters[field] = updates[field]
        if "settings" in updates:
            assignments.append("settings = settings || CAST(:settings AS jsonb)")
            parameters["settings"] = json.dumps(updates["settings"])
        if assignments:
            assignments.append("updated_at = now()")
            await self.session.execute(
                text(
                    f"""
                    UPDATE public.profiles
                       SET {", ".join(assignments)}
                     WHERE user_id = :user_id
                    """
                ),
                parameters,
            )
        return await self.get_profile(user_id)

    async def update_onboarding_step(
        self,
        user_id: UUID,
        step: str,
    ) -> dict[str, Any] | None:
        await self.session.execute(
            text(
                """
                INSERT INTO public.profiles (user_id)
                VALUES (:user_id)
                ON CONFLICT (user_id) DO NOTHING
                """
            ),
            {"user_id": user_id},
        )
        await self.session.execute(
            text(
                """
                UPDATE public.profiles
                   SET onboarding_step = :step, updated_at = now()
                 WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id, "step": step},
        )
        return await self.get_profile(user_id)

    async def list_targets(self, user_id: UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT id, title, company, deadline, priority, status, created_at, updated_at
                FROM public.target_roles
                WHERE user_id = :user_id
                ORDER BY deadline NULLS LAST, priority DESC, created_at
                """
            ),
            {"user_id": user_id},
        )
        return [dict(row) for row in result.mappings().all()]

    async def create_target(
        self,
        user_id: UUID,
        target: dict[str, Any],
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                INSERT INTO public.target_roles (user_id, title, company, deadline, priority)
                VALUES (:user_id, :title, :company, :deadline, :priority)
                RETURNING id, title, company, deadline, priority, status, created_at, updated_at
                """
            ),
            {"user_id": user_id, **target},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def update_target(
        self,
        user_id: UUID,
        target_id: UUID,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        allowed_columns = {"title", "company", "deadline", "priority", "status"}
        assignments = [
            f"{column} = :{column}"
            for column in allowed_columns
            if column in updates
        ]
        if assignments:
            assignments.append("updated_at = now()")
            result = await self.session.execute(
                text(
                    f"""
                    UPDATE public.target_roles
                       SET {", ".join(assignments)}
                     WHERE user_id = :user_id AND id = :target_id
                    RETURNING id, title, company, deadline, priority, status, created_at, updated_at
                    """
                ),
                {"user_id": user_id, "target_id": target_id, **updates},
            )
            row = result.mappings().one_or_none()
            return dict(row) if row is not None else None

        result = await self.session.execute(
            text(
                """
                SELECT id, title, company, deadline, priority, status, created_at, updated_at
                FROM public.target_roles
                WHERE user_id = :user_id AND id = :target_id
                """
            ),
            {"user_id": user_id, "target_id": target_id},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def delete_target(self, user_id: UUID, target_id: UUID) -> bool:
        result = await self.session.execute(
            text(
                """
                DELETE FROM public.target_roles
                WHERE user_id = :user_id AND id = :target_id
                RETURNING id
                """
            ),
            {"user_id": user_id, "target_id": target_id},
        )
        return result.scalar_one_or_none() is not None

    async def list_skills(self) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT id, slug, name, category, half_life_days
                FROM public.skills
                WHERE is_active
                ORDER BY category, name
                """
            )
        )
        return [dict(row) for row in result.mappings().all()]

    async def list_user_skills(self, user_id: UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT
                    s.id,
                    s.slug,
                    s.name,
                    s.category,
                    s.half_life_days,
                    us.claimed_level,
                    us.claimed_at,
                    status.proficiency,
                    COALESCE(status.confidence, 0)::float8 AS confidence,
                    COALESCE(status.evidence_count, 0)::int AS evidence_count,
                    status.last_evidence_at,
                    status.claimed_minus_demonstrated_gap AS gap,
                    COALESCE(status.model_version, 'beta-v1') AS model_version
                FROM public.skills AS s
                LEFT JOIN public.user_skills AS us
                  ON us.skill_id = s.id
                 AND us.user_id = :user_id
                LEFT JOIN public.user_skill_status AS status
                  ON status.skill_id = s.id
                 AND status.user_id = :user_id
                WHERE s.is_active
                ORDER BY s.category, s.name
                """
            ),
            {"user_id": user_id},
        )
        return [dict(row) for row in result.mappings().all()]

    async def set_claimed_skills(
        self,
        user_id: UUID,
        claims: list[tuple[UUID, int | None]],
    ) -> None:
        if not claims:
            return
        await self.session.execute(
            text(
                """
                INSERT INTO public.user_skills (user_id, skill_id, claimed_level, claimed_at)
                VALUES (:user_id, :skill_id, :claimed_level, now())
                ON CONFLICT (user_id, skill_id) DO UPDATE
                   SET claimed_level = EXCLUDED.claimed_level,
                       claimed_at = EXCLUDED.claimed_at,
                       updated_at = now()
                """
            ),
            [
                {
                    "user_id": user_id,
                    "skill_id": skill_id,
                    "claimed_level": claimed_level,
                }
                for skill_id, claimed_level in claims
            ],
        )

    async def list_skill_evidence(
        self,
        user_id: UUID,
        skill_id: UUID,
        *,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT
                    e.id,
                    e.source,
                    e.score,
                    e.weight,
                    e.difficulty,
                    e.integrity_flags,
                    e.source_ref,
                    e.occurred_at,
                    e.created_at,
                    e.supersedes_id,
                    EXISTS (
                        SELECT 1
                        FROM public.skill_evidence AS correction
                        WHERE correction.supersedes_id = e.id
                    ) AS superseded
                FROM public.skill_evidence AS e
                WHERE e.user_id = :user_id
                  AND e.skill_id = :skill_id
                ORDER BY e.occurred_at DESC, e.created_at DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "skill_id": skill_id, "limit": limit},
        )
        return [dict(row) for row in result.mappings().all()]

    async def get_daily_plan(
        self,
        user_id: UUID,
        plan_date: date,
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT id, plan_date, generated_by, rationale, status, created_at
                FROM public.daily_plans
                WHERE user_id = :user_id AND plan_date = :plan_date
                """
            ),
            {"user_id": user_id, "plan_date": plan_date},
        )
        plan = result.mappings().one_or_none()
        if plan is None:
            return None

        items_result = await self.session.execute(
            text(
                """
                SELECT
                    id, kind, ref_id, title, est_minutes, priority_score,
                    rationale, status, completed_at
                FROM public.plan_items
                WHERE user_id = :user_id AND plan_id = :plan_id
                ORDER BY created_at, id
                """
            ),
            {"user_id": user_id, "plan_id": plan["id"]},
        )
        return {**dict(plan), "items": [dict(row) for row in items_result.mappings().all()]}

    async def list_due_revisions(self, user_id: UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT
                    card.id,
                    card.skill_id,
                    card.problem_id,
                    card.due_at,
                    skill.name AS skill_name,
                    problem.title AS problem_title
                FROM public.revision_cards AS card
                LEFT JOIN public.skills AS skill ON skill.id = card.skill_id
                LEFT JOIN public.problems AS problem ON problem.id = card.problem_id
                WHERE card.user_id = :user_id
                  AND card.due_at <= now()
                ORDER BY card.due_at, card.id
                LIMIT 100
                """
            ),
            {"user_id": user_id},
        )
        return [dict(row) for row in result.mappings().all()]

    async def get_frontier_drill(self, user_id: UUID) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT problem.id, problem.title, problem.difficulty
                FROM public.problems AS problem
                WHERE problem.source = 'authored'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM public.drill_attempts AS attempt
                      WHERE attempt.user_id = :user_id
                        AND attempt.problem_id = problem.id
                        AND attempt.status = 'passed'
                        AND attempt.judged
                  )
                ORDER BY
                    CASE problem.difficulty
                        WHEN 'easy' THEN 1
                        WHEN 'medium' THEN 2
                        ELSE 3
                    END,
                    problem.slug
                LIMIT 1
                """
            ),
            {"user_id": user_id},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def save_daily_plan(
        self,
        user_id: UUID,
        plan_date: date,
        plan: DailyPlan,
    ) -> UUID:
        result = await self.session.execute(
            text(
                """
                INSERT INTO public.daily_plans (
                    user_id, plan_date, items, generated_by, rationale, status
                )
                VALUES (:user_id, :plan_date, '[]'::jsonb, 'deterministic', :rationale, 'active')
                ON CONFLICT (user_id, plan_date) DO UPDATE
                   SET items = '[]'::jsonb,
                       generated_by = 'deterministic',
                       rationale = EXCLUDED.rationale,
                       status = 'active',
                       updated_at = now()
                RETURNING id
                """
            ),
            {
                "user_id": user_id,
                "plan_date": plan_date,
                "rationale": f"Deterministic plan; {plan.total_minutes} of "
                f"{plan.budget_minutes} minutes scheduled.",
            },
        )
        plan_id_value: object = result.scalar_one()
        if not isinstance(plan_id_value, UUID):
            raise RuntimeError("The daily-plan insert did not return a UUID.")
        plan_id = plan_id_value

        await self.session.execute(
            text(
                """
                DELETE FROM public.plan_items
                WHERE user_id = :user_id AND plan_id = :plan_id
                """
            ),
            {"user_id": user_id, "plan_id": plan_id},
        )
        if plan.items:
            await self.session.execute(
                text(
                    """
                    INSERT INTO public.plan_items (
                        user_id, plan_id, kind, ref_id, title, est_minutes,
                        priority_score, rationale
                    )
                    VALUES (
                        :user_id, :plan_id, :kind, :ref_id, :title, :est_minutes,
                        :priority_score, :rationale
                    )
                    """
                ),
                [
                    self._plan_item_params(user_id, plan_id, item)
                    for item in plan.items
                ],
            )
        return plan_id

    async def update_plan_item(
        self,
        user_id: UUID,
        item_id: UUID,
        status: str,
    ) -> tuple[dict[str, Any] | None, bool]:
        existing_result = await self.session.execute(
            text(
                """
                SELECT
                    item.id,
                    item.plan_id,
                    item.kind,
                    item.ref_id,
                    item.title,
                    item.est_minutes,
                    item.priority_score,
                    item.rationale,
                    item.status,
                    item.completed_at,
                    CASE
                        WHEN item.kind = 'revision' THEN EXISTS (
                            SELECT 1
                            FROM public.revision_reviews AS review
                            JOIN public.daily_plans AS plan ON plan.id = item.plan_id
                            WHERE review.user_id = item.user_id
                              AND review.card_id = item.ref_id
                              AND review.reviewed_at >= plan.created_at
                        )
                        WHEN item.kind = 'drill' THEN EXISTS (
                            SELECT 1
                            FROM public.drill_attempts AS attempt
                            JOIN public.daily_plans AS plan ON plan.id = item.plan_id
                            WHERE attempt.user_id = item.user_id
                              AND attempt.problem_id = item.ref_id
                              AND attempt.status = 'passed'
                              AND attempt.judged
                              AND attempt.finished_at >= plan.created_at
                        )
                        WHEN item.kind IN ('mock', 'defense') THEN EXISTS (
                            SELECT 1
                            FROM public.mock_sessions AS session
                            JOIN public.daily_plans AS plan ON plan.id = item.plan_id
                            WHERE session.user_id = item.user_id
                              AND session.status = 'completed'
                              AND session.finished_at >= plan.created_at
                              AND session.kind = CASE
                                  WHEN item.kind = 'defense' THEN 'project_defense'
                                  ELSE item.kind
                              END
                        )
                        ELSE false
                    END AS activity_complete
                FROM public.plan_items AS item
                WHERE item.id = :item_id AND item.user_id = :user_id
                """
            ),
            {"user_id": user_id, "item_id": item_id},
        )
        existing = existing_result.mappings().one_or_none()
        if existing is None:
            return None, False
        activity_complete = bool(existing["activity_complete"])
        if status == "completed" and not activity_complete:
            return dict(existing), False

        result = await self.session.execute(
            text(
                """
                UPDATE public.plan_items
                   SET status = :status,
                       completed_at = CASE WHEN :status = 'completed' THEN now() ELSE NULL END
                 WHERE id = :item_id
                   AND user_id = :user_id
                RETURNING id, plan_id, kind, ref_id, title, est_minutes,
                          priority_score, rationale, status, completed_at
                """
            ),
            {"user_id": user_id, "item_id": item_id, "status": status},
        )
        row = result.mappings().one_or_none()
        return (dict(row), activity_complete) if row is not None else (None, False)

    @staticmethod
    def _plan_item_params(
        user_id: UUID,
        plan_id: UUID,
        item: PlannedItem,
    ) -> dict[str, Any]:
        candidate = item.candidate
        ref_id: UUID | None
        try:
            ref_id = UUID(candidate.id)
        except ValueError:
            ref_id = None
        return {
            "user_id": user_id,
            "plan_id": plan_id,
            "kind": candidate.kind,
            "ref_id": ref_id,
            "title": candidate.title,
            "est_minutes": candidate.est_minutes,
            "priority_score": item.priority_score,
            "rationale": item.rationale,
        }


class LeetCodeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_account(self, user_id: UUID) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT username, last_synced_at, sync_status, stats, daily_challenge,
                       created_at, updated_at
                FROM public.leetcode_accounts
                WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def connect(self, user_id: UUID, username: str, *, enabled: bool) -> dict[str, Any]:
        existing = await self.get_account(user_id)
        username_changed = existing is not None and existing["username"] != username
        if username_changed:
            await self.session.execute(
                text(
                    """
                    UPDATE public.sync_jobs
                       SET status = 'cancelled', finished_at = now()
                     WHERE user_id = :user_id AND kind = 'leetcode'
                       AND status IN ('queued', 'running')
                    """
                ),
                {"user_id": user_id},
            )
            await self.session.execute(
                text(
                    """
                    DELETE FROM public.sync_jobs
                    WHERE user_id = :user_id AND kind = 'leetcode'
                    """
                ),
                {"user_id": user_id},
            )
            await self.session.execute(
                text("DELETE FROM public.leetcode_submissions WHERE user_id = :user_id"),
                {"user_id": user_id},
            )
        result = await self.session.execute(
            text(
                """
                INSERT INTO public.leetcode_accounts (user_id, username, sync_status)
                VALUES (:user_id, :username, :sync_status)
                ON CONFLICT (user_id) DO UPDATE
                   SET username = EXCLUDED.username,
                       sync_status = EXCLUDED.sync_status,
                       last_synced_at = CASE
                       WHEN :username_changed THEN NULL ELSE leetcode_accounts.last_synced_at
                       END,
                       stats = CASE
                       WHEN :username_changed THEN '{}'::jsonb ELSE leetcode_accounts.stats
                       END,
                       daily_challenge = CASE
                       WHEN :username_changed THEN '{}'::jsonb
                       ELSE leetcode_accounts.daily_challenge
                       END,
                       updated_at = now()
                RETURNING username, last_synced_at, sync_status, stats, daily_challenge,
                          created_at, updated_at
                """
            ),
            {
                "user_id": user_id,
                "username": username,
                "sync_status": "stale" if enabled else "degraded",
                "username_changed": username_changed,
            },
        )
        return dict(result.mappings().one())

    async def enqueue_sync(self, user_id: UUID) -> UUID:
        account_result = await self.session.execute(
            text(
                """
                SELECT account.username, account.last_synced_at,
                       latest_job.created_at AS last_attempt_at,
                       latest_job.status AS last_job_status
                FROM public.leetcode_accounts AS account
                LEFT JOIN LATERAL (
                    SELECT created_at, status
                    FROM public.sync_jobs
                    WHERE user_id = account.user_id AND kind = 'leetcode'
                    ORDER BY created_at DESC, id DESC
                    LIMIT 1
                ) AS latest_job ON true
                WHERE account.user_id = :user_id AND account.sync_status != 'disconnected'
                FOR UPDATE OF account
                """
            ),
            {"user_id": user_id},
        )
        account = account_result.mappings().one_or_none()
        if account is None:
            raise LookupError("Connect a LeetCode username before syncing.")
        last_attempt = account["last_attempt_at"]
        now = datetime.now(UTC)
        if account["last_job_status"] in {"queued", "running"}:
            if isinstance(last_attempt, datetime) and last_attempt > now - timedelta(minutes=5):
                raise TimeoutError("A sync is already queued or running.")
            await self.session.execute(
                text(
                    """
                    UPDATE public.sync_jobs
                       SET status = 'failed', finished_at = now(), error = 'worker_timeout'
                     WHERE user_id = :user_id AND kind = 'leetcode'
                       AND status IN ('queued', 'running')
                    """
                ),
                {"user_id": user_id},
            )
        elif isinstance(last_attempt, datetime) and last_attempt > now - timedelta(seconds=60):
            raise TimeoutError("A sync was attempted recently. Wait before trying again.")

        await self.session.execute(
            text(
                """
                UPDATE public.leetcode_accounts
                   SET sync_status = 'stale', updated_at = now()
                 WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id},
        )
        result = await self.session.execute(
            text(
                """
                INSERT INTO public.sync_jobs (user_id, kind, status)
                VALUES (:user_id, 'leetcode', 'queued')
                RETURNING id
                """
            ),
            {"user_id": user_id},
        )
        job_id: object = result.scalar_one()
        if not isinstance(job_id, UUID):
            raise RuntimeError("The LeetCode sync job did not return a UUID.")
        return job_id

    async def claim_sync_job(self, user_id: UUID, job_id: UUID) -> str | None:
        result = await self.session.execute(
            text(
                """
                UPDATE public.sync_jobs
                   SET status = 'running', started_at = now(), error = NULL
                 WHERE id = :job_id AND user_id = :user_id
                   AND kind = 'leetcode' AND status = 'queued'
                RETURNING id
                """
            ),
            {"user_id": user_id, "job_id": job_id},
        )
        if result.scalar_one_or_none() is None:
            return None
        account = await self.session.execute(
            text(
                """
                SELECT username
                FROM public.leetcode_accounts
                WHERE user_id = :user_id AND sync_status != 'disconnected'
                """
            ),
            {"user_id": user_id},
        )
        row = account.mappings().one_or_none()
        return str(row["username"]) if row is not None else None

    async def complete_sync(
        self,
        user_id: UUID,
        job_id: UUID,
        submissions: list[AcceptedSubmission],
    ) -> dict[str, int]:
        active_job = await self.session.execute(
            text(
                """
                SELECT 1
                FROM public.sync_jobs AS job
                JOIN public.leetcode_accounts AS account ON account.user_id = job.user_id
                WHERE job.id = :job_id AND job.user_id = :user_id
                  AND job.kind = 'leetcode' AND job.status = 'running'
                  AND account.sync_status != 'disconnected'
                """
            ),
            {"job_id": job_id, "user_id": user_id},
        )
        if active_job.scalar_one_or_none() is None:
            return {"received": len(submissions), "inserted": 0, "evidence_created": 0}

        inserted = 0
        evidence_created = 0
        for submission in sorted(
            submissions,
            key=lambda item: (item.accepted_at, item.submission_id),
        ):
            created, created_evidence = await self.record_submission(
                user_id,
                submission,
                origin="sync",
            )
            inserted += int(created)
            evidence_created += int(created_evidence)
        await self.session.execute(
            text(
                """
                UPDATE public.sync_jobs
                   SET status = 'completed', finished_at = now(),
                       stats = jsonb_build_object(
                           'received', :received,
                           'inserted', :inserted,
                           'evidence_created', :evidence_created
                       )
                 WHERE id = :job_id AND user_id = :user_id AND kind = 'leetcode'
                """
            ),
            {
                "job_id": job_id,
                "user_id": user_id,
                "received": len(submissions),
                "inserted": inserted,
                "evidence_created": evidence_created,
            },
        )
        await self.session.execute(
            text(
                """
                UPDATE public.leetcode_accounts
                   SET sync_status = 'connected', last_synced_at = now(), updated_at = now()
                 WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id},
        )
        return {
            "received": len(submissions),
            "inserted": inserted,
            "evidence_created": evidence_created,
        }

    async def fail_sync(self, user_id: UUID, job_id: UUID, error_code: str) -> None:
        await self.session.execute(
            text(
                """
                UPDATE public.sync_jobs
                   SET status = 'failed', finished_at = now(), error = :error
                 WHERE id = :job_id AND user_id = :user_id AND kind = 'leetcode'
                   AND status = 'running'
                """
            ),
            {"job_id": job_id, "user_id": user_id, "error": error_code[:80]},
        )
        await self.session.execute(
            text(
                """
                UPDATE public.leetcode_accounts
                   SET sync_status = CASE
                           WHEN last_synced_at IS NULL THEN 'degraded'
                           ELSE 'stale'
                       END,
                       updated_at = now()
                 WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id},
        )

    async def get_sync_job(self, user_id: UUID, job_id: UUID) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT id, status, started_at, finished_at, error, stats, created_at
                FROM public.sync_jobs
                WHERE id = :job_id AND user_id = :user_id AND kind = 'leetcode'
                """
            ),
            {"job_id": job_id, "user_id": user_id},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def latest_sync_job(self, user_id: UUID) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT id, status, started_at, finished_at, error, stats, created_at
                FROM public.sync_jobs
                WHERE user_id = :user_id AND kind = 'leetcode'
                ORDER BY created_at DESC, id DESC
                LIMIT 1
                """
            ),
            {"user_id": user_id},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def record_submission(
        self,
        user_id: UUID,
        submission: AcceptedSubmission,
        *,
        origin: Literal["sync", "manual", "import"],
    ) -> tuple[bool, bool]:
        result = await self.session.execute(
            text(
                """
                INSERT INTO public.leetcode_submissions (
                    user_id, submission_id, title_slug, title, difficulty,
                    accepted_at, origin
                )
                VALUES (
                    :user_id, :submission_id, :title_slug, :title, :difficulty,
                    :accepted_at, :origin
                )
                ON CONFLICT (user_id, submission_id) DO NOTHING
                RETURNING id
                """
            ),
            {
                "user_id": user_id,
                "submission_id": submission.submission_id,
                "title_slug": submission.title_slug,
                "title": submission.title,
                "difficulty": submission.difficulty,
                "accepted_at": submission.accepted_at,
                "origin": origin,
            },
        )
        if result.scalar_one_or_none() is None:
            return False, False

        skill_result = await self.session.execute(
            text("SELECT id FROM public.skills WHERE slug = 'dsa-problem-solving' AND is_active")
        )
        skill_id = skill_result.scalar_one_or_none()
        if not isinstance(skill_id, UUID):
            raise RuntimeError("The LeetCode evidence skill is missing from the taxonomy.")

        source: Literal["leetcode_sync", "leetcode_manual"] = (
            "leetcode_sync" if origin == "sync" else "leetcode_manual"
        )
        prior_result = await self.session.execute(
            text(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM public.skill_evidence
                    WHERE user_id = :user_id
                      AND skill_id = :skill_id
                      AND occurred_at <= :occurred_at
                      AND occurred_at > :occurred_at - interval '7 days'
                )
                """
            ),
            {
                "user_id": user_id,
                "skill_id": skill_id,
                "occurred_at": submission.accepted_at,
            },
        )
        repeated_within_7d = bool(prior_result.scalar_one())
        weight = evidence_weight(
            source,
            submission.difficulty,
            repeated_within_7d=repeated_within_7d,
        )
        evidence_result = await self.session.execute(
            text(
                """
                INSERT INTO public.skill_evidence (
                    user_id, skill_id, source, score, weight, difficulty,
                    integrity_flags, source_ref, occurred_at, idempotency_key
                )
                VALUES (
                    :user_id, :skill_id, :source, 1, :weight, :difficulty,
                    CAST(:integrity_flags AS jsonb), :source_ref, :occurred_at,
                    :idempotency_key
                )
                ON CONFLICT (user_id, source, source_ref) DO NOTHING
                RETURNING id
                """
            ),
            {
                "user_id": user_id,
                "skill_id": skill_id,
                "source": source,
                "weight": weight,
                "difficulty": submission.difficulty,
                "integrity_flags": json.dumps(
                    {
                        "verification": (
                            "public_metadata" if origin == "sync" else "user_confirmed"
                        ),
                        "self_reported": origin != "sync",
                        "origin": origin,
                    }
                ),
                "source_ref": submission.submission_id,
                "occurred_at": submission.accepted_at,
                "idempotency_key": f"leetcode:{origin}:{submission.submission_id}",
            },
        )
        return True, evidence_result.scalar_one_or_none() is not None

    async def list_submissions(self, user_id: UUID, *, limit: int = 100) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT submission_id, title_slug, title, difficulty, accepted_at, origin
                FROM public.leetcode_submissions
                WHERE user_id = :user_id
                ORDER BY accepted_at DESC, submission_id DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "limit": min(max(limit, 1), 100)},
        )
        return [dict(row) for row in result.mappings().all()]

    async def get_activity(self, user_id: UUID) -> tuple[str, set[date]]:
        timezone_result = await self.session.execute(
            text(
                """
                SELECT COALESCE(
                    (SELECT timezone FROM public.profiles WHERE user_id = :user_id),
                    'UTC'
                )
                """
            ),
            {"user_id": user_id},
        )
        timezone = str(timezone_result.scalar_one())
        result = await self.session.execute(
            text(
                """
                SELECT DISTINCT (accepted_at AT TIME ZONE :timezone)::date AS activity_day
                FROM public.leetcode_submissions
                WHERE user_id = :user_id
                ORDER BY activity_day DESC
                """
            ),
            {"user_id": user_id, "timezone": timezone},
        )
        return timezone, {row["activity_day"] for row in result.mappings().all()}

    async def daily_completion(
        self,
        user_id: UUID,
        challenge: DailyChallenge,
        timezone: str,
    ) -> str | None:
        result = await self.session.execute(
            text(
                """
                SELECT origin
                FROM public.leetcode_submissions
                WHERE user_id = :user_id
                  AND title_slug = :title_slug
                  AND (accepted_at AT TIME ZONE :timezone)::date = :challenge_date
                ORDER BY accepted_at DESC
                LIMIT 1
                """
            ),
            {
                "user_id": user_id,
                "title_slug": challenge.title_slug,
                "timezone": timezone,
                "challenge_date": challenge.challenge_date,
            },
        )
        value = result.scalar_one_or_none()
        return str(value) if value is not None else None

    async def get_cached_daily_challenge(self, user_id: UUID) -> DailyChallenge | None:
        result = await self.session.execute(
            text(
                """
                SELECT daily_challenge
                FROM public.leetcode_accounts
                WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id},
        )
        value = result.scalar_one_or_none()
        if not isinstance(value, dict):
            return None
        fetched_at_value = value.get("fetched_at")
        if not isinstance(fetched_at_value, str):
            return None
        try:
            fetched_at = datetime.fromisoformat(fetched_at_value)
            if fetched_at.tzinfo is None:
                return None
            age = datetime.now(UTC) - fetched_at.astimezone(UTC)
            if age < timedelta(0) or age > timedelta(minutes=5):
                return None
            return DailyChallenge.model_validate(
                {key: item for key, item in value.items() if key != "fetched_at"}
            )
        except ValueError:
            return None

    async def save_daily_challenge(self, user_id: UUID, challenge: DailyChallenge) -> None:
        await self.session.execute(
            text(
                """
                UPDATE public.leetcode_accounts
                   SET daily_challenge = CAST(:daily_challenge AS jsonb), updated_at = now()
                 WHERE user_id = :user_id
                """
            ),
            {
                "user_id": user_id,
                "daily_challenge": json.dumps(
                    {
                        **challenge.model_dump(mode="json"),
                        "fetched_at": datetime.now(UTC).isoformat(),
                    }
                ),
            },
        )

    async def disconnect(self, user_id: UUID) -> bool:
        await self.session.execute(
            text(
                """
                UPDATE public.sync_jobs
                   SET status = 'cancelled', finished_at = now()
                 WHERE user_id = :user_id AND kind = 'leetcode'
                   AND status IN ('queued', 'running')
                """
            ),
            {"user_id": user_id},
        )
        account = await self.session.execute(
            text("DELETE FROM public.leetcode_accounts WHERE user_id = :user_id RETURNING user_id"),
            {"user_id": user_id},
        )
        existed = account.scalar_one_or_none() is not None
        await self.session.execute(
            text(
                """
                DELETE FROM public.sync_jobs
                WHERE user_id = :user_id AND kind = 'leetcode'
                  AND status IN ('failed', 'completed', 'cancelled')
                """
            ),
            {"user_id": user_id},
        )
        await self.session.execute(
            text("DELETE FROM public.leetcode_submissions WHERE user_id = :user_id"),
            {"user_id": user_id},
        )
        return existed

    async def account_status(self, user_id: UUID) -> dict[str, Any]:
        account = await self.get_account(user_id)
        timezone, active_days = await self.get_activity(user_id)
        job = await self.latest_sync_job(user_id)
        return {
            "connected": account is not None,
            "username": account["username"] if account else None,
            "sync_status": account["sync_status"] if account else "disconnected",
            "last_synced_at": account["last_synced_at"] if account else None,
            "stats": account["stats"] if account else {},
            "streak": calculate_streak_from_days(
                active_days,
                datetime.now(ZoneInfo(timezone)).date(),
            ),
            "streak_timezone": timezone,
            "latest_job": job,
        }
