from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.planner import DailyPlan, PlannedItem


class EvidenceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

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
