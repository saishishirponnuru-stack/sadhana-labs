BEGIN;

ALTER TABLE public.problems
    ADD COLUMN IF NOT EXISTS hints jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS solution_md text NOT NULL DEFAULT '';

ALTER TABLE public.drill_attempts
    ADD COLUMN IF NOT EXISTS timed boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS judged boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS complexity_claim text,
    ADD COLUMN IF NOT EXISTS explanation text,
    ADD COLUMN IF NOT EXISTS idempotency_key text,
    ADD COLUMN IF NOT EXISTS request_hash text,
    ADD COLUMN IF NOT EXISTS execution_count integer NOT NULL DEFAULT 0;

ALTER TABLE public.drill_attempts
    ADD CONSTRAINT drill_attempts_complexity_claim_length
        CHECK (complexity_claim IS NULL OR length(complexity_claim) <= 80),
    ADD CONSTRAINT drill_attempts_explanation_length
        CHECK (explanation IS NULL OR length(explanation) <= 4000),
    ADD CONSTRAINT drill_attempts_idempotency_key_length
        CHECK (idempotency_key IS NULL OR length(idempotency_key) BETWEEN 1 AND 128),
    ADD CONSTRAINT drill_attempts_request_hash_format
        CHECK (request_hash IS NULL OR request_hash ~ '^[0-9a-f]{64}$'),
    ADD CONSTRAINT drill_attempts_execution_count_nonnegative
        CHECK (execution_count >= 0);

ALTER TABLE public.problems
    ADD CONSTRAINT authored_problem_has_complete_test_suite
        CHECK (
            source != 'authored'
            OR (
                jsonb_typeof(tests -> 'visible') = 'array'
                AND jsonb_array_length(tests -> 'visible') > 0
                AND jsonb_typeof(tests -> 'hidden') = 'array'
                AND jsonb_array_length(tests -> 'hidden') > 0
                AND jsonb_typeof(hints) = 'array'
                AND jsonb_array_length(hints) > 0
                AND length(trim(solution_md)) > 0
            )
        );

CREATE OR REPLACE FUNCTION public.validate_plan_item_completion()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    activity_complete boolean;
BEGIN
    IF NEW.status <> 'completed' THEN
        NEW.completed_at := NULL;
        RETURN NEW;
    END IF;

    SELECT CASE
        WHEN NEW.kind = 'revision' THEN EXISTS (
            SELECT 1
            FROM public.revision_reviews AS review
            WHERE review.user_id = NEW.user_id
              AND review.card_id = NEW.ref_id
              AND review.reviewed_at >= plan.created_at
        )
        WHEN NEW.kind = 'drill' THEN EXISTS (
            SELECT 1
            FROM public.drill_attempts AS attempt
            WHERE attempt.user_id = NEW.user_id
              AND attempt.problem_id = NEW.ref_id
              AND attempt.status = 'passed'
              AND attempt.judged
              AND attempt.finished_at >= plan.created_at
        )
        WHEN NEW.kind IN ('mock', 'defense') THEN EXISTS (
            SELECT 1
            FROM public.mock_sessions AS session
            WHERE session.user_id = NEW.user_id
              AND session.status = 'completed'
              AND session.finished_at >= plan.created_at
              AND session.kind = CASE
                  WHEN NEW.kind = 'defense' THEN 'project_defense'
                  ELSE NEW.kind
              END
        )
        ELSE false
    END
      INTO activity_complete
      FROM public.daily_plans AS plan
     WHERE plan.id = NEW.plan_id
       AND plan.user_id = NEW.user_id;

    IF activity_complete IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'A plan item can only be completed after its linked activity is completed.'
            USING ERRCODE = '23514';
    END IF;

    NEW.completed_at := COALESCE(NEW.completed_at, pg_catalog.clock_timestamp());
    RETURN NEW;
END;
$$;

CREATE INDEX IF NOT EXISTS drill_attempts_user_problem_started_idx
    ON public.drill_attempts (user_id, problem_id, started_at DESC);

CREATE INDEX IF NOT EXISTS drill_attempts_user_started_idx
    ON public.drill_attempts (user_id, started_at DESC);

CREATE UNIQUE INDEX IF NOT EXISTS drill_attempts_user_idempotency_idx
    ON public.drill_attempts (user_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS revision_cards_one_problem_per_user_idx
    ON public.revision_cards (user_id, problem_id)
    WHERE problem_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS revision_cards_one_skill_per_user_idx
    ON public.revision_cards (user_id, skill_id)
    WHERE skill_id IS NOT NULL;

COMMIT;
