CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;

CREATE SCHEMA IF NOT EXISTS langgraph_checkpoint;
REVOKE ALL ON SCHEMA langgraph_checkpoint FROM PUBLIC, anon, authenticated;
GRANT USAGE, CREATE ON SCHEMA langgraph_checkpoint TO service_role;

CREATE TABLE public.profiles (
    user_id uuid PRIMARY KEY REFERENCES auth.users (id) ON DELETE CASCADE,
    display_name text,
    avatar_url text,
    timezone text NOT NULL DEFAULT 'Asia/Kolkata',
    target_graduation_year integer CHECK (
        target_graduation_year IS NULL OR target_graduation_year BETWEEN 2020 AND 2100
    ),
    onboarding_step text NOT NULL DEFAULT 'welcome',
    settings jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.target_roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    title text NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 160),
    company text CHECK (company IS NULL OR length(company) <= 160),
    deadline date,
    priority smallint NOT NULL DEFAULT 0 CHECK (priority BETWEEN 0 AND 5),
    status text NOT NULL DEFAULT 'interested'
        CHECK (status IN ('interested', 'preparing', 'applied', 'closed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.skills (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9][a-z0-9_-]{0,63}$'),
    name text NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 120),
    category text NOT NULL CHECK (
        category IN ('dsa', 'language', 'cs_fundamentals', 'ml', 'web', 'tools', 'communication')
    ),
    half_life_days integer NOT NULL CHECK (half_life_days > 0),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.user_skills (
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    skill_id uuid NOT NULL REFERENCES public.skills (id) ON DELETE RESTRICT,
    claimed_level smallint CHECK (claimed_level IS NULL OR claimed_level BETWEEN 0 AND 5),
    claimed_at timestamptz,
    alpha double precision NOT NULL DEFAULT 2 CHECK (alpha >= 2),
    beta double precision NOT NULL DEFAULT 2 CHECK (beta >= 2),
    proficiency double precision NOT NULL DEFAULT 0.5 CHECK (proficiency BETWEEN 0 AND 1),
    confidence double precision NOT NULL DEFAULT 0 CHECK (confidence BETWEEN 0 AND 1),
    evidence_count integer NOT NULL DEFAULT 0 CHECK (evidence_count >= 0),
    last_evidence_at timestamptz,
    computed_at timestamptz NOT NULL DEFAULT now(),
    model_version text NOT NULL DEFAULT 'beta-v1',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, skill_id)
);

CREATE TABLE public.skill_evidence (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    skill_id uuid NOT NULL REFERENCES public.skills (id) ON DELETE RESTRICT,
    source text NOT NULL CHECK (
        source IN ('drill', 'mock', 'defense', 'leetcode_sync', 'leetcode_manual', 'quiz')
    ),
    score double precision NOT NULL CHECK (score BETWEEN 0 AND 1),
    weight double precision NOT NULL CHECK (weight > 0 AND weight <= 1.5),
    difficulty text NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
    integrity_flags jsonb NOT NULL DEFAULT '{}'::jsonb,
    source_ref text NOT NULL CHECK (length(trim(source_ref)) BETWEEN 1 AND 512),
    occurred_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    supersedes_id uuid REFERENCES public.skill_evidence (id) ON DELETE RESTRICT,
    idempotency_key text,
    UNIQUE (user_id, source, source_ref),
    UNIQUE (supersedes_id)
);

CREATE UNIQUE INDEX skill_evidence_idempotency_idx
    ON public.skill_evidence (user_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE TABLE public.leetcode_accounts (
    user_id uuid PRIMARY KEY REFERENCES auth.users (id) ON DELETE CASCADE,
    username text NOT NULL CHECK (length(trim(username)) BETWEEN 1 AND 64),
    last_synced_at timestamptz,
    sync_status text NOT NULL DEFAULT 'disconnected'
        CHECK (sync_status IN ('connected', 'stale', 'degraded', 'disconnected')),
    stats jsonb NOT NULL DEFAULT '{}'::jsonb,
    calendar jsonb NOT NULL DEFAULT '{}'::jsonb,
    streak integer NOT NULL DEFAULT 0 CHECK (streak >= 0),
    daily_challenge jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.leetcode_submissions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    submission_id text NOT NULL CHECK (length(trim(submission_id)) BETWEEN 1 AND 128),
    title_slug text NOT NULL CHECK (length(trim(title_slug)) BETWEEN 1 AND 160),
    title text NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 240),
    difficulty text NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
    tags text[] NOT NULL DEFAULT '{}',
    accepted_at timestamptz NOT NULL,
    origin text NOT NULL CHECK (origin IN ('sync', 'manual', 'import')),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, submission_id)
);

CREATE TABLE public.github_connections (
    user_id uuid PRIMARY KEY REFERENCES auth.users (id) ON DELETE CASCADE,
    encrypted_pat text NOT NULL,
    expires_at timestamptz NOT NULL,
    granted_scopes text[] NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.github_repos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    owner text NOT NULL,
    name text NOT NULL,
    default_branch text,
    indexed_sha text,
    status text NOT NULL DEFAULT 'connected'
        CHECK (status IN ('connected', 'indexing', 'indexed', 'stale', 'error', 'disconnected')),
    last_indexed_at timestamptz,
    file_count integer NOT NULL DEFAULT 0 CHECK (file_count >= 0),
    chunk_count integer NOT NULL DEFAULT 0 CHECK (chunk_count >= 0),
    excluded_count integer NOT NULL DEFAULT 0 CHECK (excluded_count >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, owner, name)
);

CREATE TABLE public.repo_files (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    repo_id uuid NOT NULL REFERENCES public.github_repos (id) ON DELETE CASCADE,
    path text NOT NULL,
    blob_sha text,
    language text,
    size integer NOT NULL DEFAULT 0 CHECK (size >= 0),
    status text NOT NULL CHECK (
        status IN ('indexed', 'excluded_secret', 'excluded_binary', 'excluded_size', 'skipped')
    ),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (repo_id, path)
);

CREATE TABLE public.chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    source_type text NOT NULL CHECK (source_type IN ('repo', 'jd')),
    repo_id uuid REFERENCES public.github_repos (id) ON DELETE CASCADE,
    source_id uuid,
    path text NOT NULL,
    symbol text,
    start_line integer CHECK (start_line IS NULL OR start_line > 0),
    end_line integer CHECK (end_line IS NULL OR end_line >= start_line),
    content text NOT NULL,
    content_hash text NOT NULL,
    source_sha text,
    fts tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    embedding extensions.vector(768),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((source_type = 'repo' AND repo_id IS NOT NULL) OR source_type = 'jd')
);

CREATE TABLE public.problems (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9][a-z0-9-]{0,119}$'),
    title text NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 240),
    difficulty text NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
    tags text[] NOT NULL DEFAULT '{}',
    prompt_md text NOT NULL,
    starter_code jsonb NOT NULL DEFAULT '{}'::jsonb,
    tests jsonb NOT NULL DEFAULT '{"visible":[],"hidden":[]}'::jsonb,
    source text NOT NULL CHECK (source IN ('authored', 'leetcode_metadata')),
    leetcode_slug text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.drill_attempts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    problem_id uuid NOT NULL REFERENCES public.problems (id) ON DELETE RESTRICT,
    code text NOT NULL CHECK (octet_length(code) <= 65536),
    language text NOT NULL DEFAULT 'python',
    status text NOT NULL DEFAULT 'started'
        CHECK (status IN ('started', 'running', 'passed', 'failed', 'error', 'abandoned')),
    verdict jsonb NOT NULL DEFAULT '{}'::jsonb,
    hints_used integer NOT NULL DEFAULT 0 CHECK (hints_used >= 0),
    solution_viewed boolean NOT NULL DEFAULT false,
    duration_s integer CHECK (duration_s IS NULL OR duration_s >= 0),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);

CREATE TABLE public.revision_cards (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    skill_id uuid REFERENCES public.skills (id) ON DELETE RESTRICT,
    problem_id uuid REFERENCES public.problems (id) ON DELETE RESTRICT,
    fsrs_state jsonb NOT NULL DEFAULT '{}'::jsonb,
    due_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((skill_id IS NOT NULL)::integer + (problem_id IS NOT NULL)::integer = 1)
);

CREATE TABLE public.revision_reviews (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    card_id uuid NOT NULL REFERENCES public.revision_cards (id) ON DELETE CASCADE,
    rating text NOT NULL CHECK (rating IN ('Again', 'Hard', 'Good', 'Easy')),
    reviewed_at timestamptz NOT NULL DEFAULT now(),
    retrievability double precision CHECK (
        retrievability IS NULL OR retrievability BETWEEN 0 AND 1
    ),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.daily_plans (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    plan_date date NOT NULL,
    items jsonb NOT NULL DEFAULT '[]'::jsonb,
    generated_by text NOT NULL CHECK (generated_by IN ('deterministic', 'agent')),
    rationale text NOT NULL DEFAULT '',
    status text NOT NULL DEFAULT 'generated'
        CHECK (status IN ('generated', 'active', 'completed', 'superseded')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, plan_date)
);

CREATE TABLE public.plan_items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    plan_id uuid NOT NULL REFERENCES public.daily_plans (id) ON DELETE CASCADE,
    kind text NOT NULL,
    ref_id uuid,
    title text NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 240),
    est_minutes integer NOT NULL CHECK (est_minutes > 0),
    priority_score double precision NOT NULL CHECK (priority_score BETWEEN 0 AND 1),
    rationale text NOT NULL,
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'completed', 'skipped')),
    completed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.mock_sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (
        kind IN ('technical', 'hr', 'behavioral', 'project_defense', 'dsa')
    ),
    status text NOT NULL DEFAULT 'created'
        CHECK (status IN ('created', 'active', 'completed', 'abandoned')),
    rubric jsonb NOT NULL DEFAULT '{}'::jsonb,
    scores jsonb NOT NULL DEFAULT '{}'::jsonb,
    report_md text,
    started_at timestamptz,
    finished_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.mock_messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    session_id uuid NOT NULL REFERENCES public.mock_sessions (id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('system', 'assistant', 'user')),
    content text NOT NULL,
    citations jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.companies (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    name text NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 200),
    role_title text,
    jd_text text,
    jd_url text,
    deadline date,
    status text NOT NULL DEFAULT 'researching'
        CHECK (status IN ('researching', 'preparing', 'applied', 'closed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.company_skills (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    company_id uuid NOT NULL REFERENCES public.companies (id) ON DELETE CASCADE,
    skill_id uuid NOT NULL REFERENCES public.skills (id) ON DELETE RESTRICT,
    required_level double precision CHECK (required_level BETWEEN 0 AND 1),
    source_quote text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (company_id, skill_id)
);

CREATE TABLE public.agent_runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    thread_id text NOT NULL CHECK (length(thread_id) < 255),
    kind text NOT NULL,
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled')),
    input jsonb NOT NULL DEFAULT '{}'::jsonb,
    output jsonb NOT NULL DEFAULT '{}'::jsonb,
    llm_calls integer NOT NULL DEFAULT 0 CHECK (llm_calls >= 0),
    tokens jsonb NOT NULL DEFAULT '{}'::jsonb,
    latency_ms integer CHECK (latency_ms IS NULL OR latency_ms >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.approvals (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    thread_id text NOT NULL CHECK (length(thread_id) < 255),
    payload jsonb NOT NULL,
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'expired')),
    expires_at timestamptz NOT NULL,
    decided_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.notifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    kind text NOT NULL,
    title text NOT NULL,
    body text NOT NULL,
    due_at timestamptz,
    read_at timestamptz,
    channel text NOT NULL DEFAULT 'in_app' CHECK (channel IN ('in_app', 'email')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.sync_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('leetcode', 'github', 'embed', 'backup')),
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'completed', 'failed', 'cancelled')),
    started_at timestamptz,
    finished_at timestamptz,
    error text,
    stats jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.llm_usage (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
    model text NOT NULL,
    day date NOT NULL,
    calls integer NOT NULL DEFAULT 0 CHECK (calls >= 0),
    tokens_in bigint NOT NULL DEFAULT 0 CHECK (tokens_in >= 0),
    tokens_out bigint NOT NULL DEFAULT 0 CHECK (tokens_out >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, model, day)
);

CREATE INDEX target_roles_user_deadline_idx ON public.target_roles (user_id, deadline);
CREATE INDEX user_skills_user_idx ON public.user_skills (user_id, skill_id);
CREATE INDEX skill_evidence_user_skill_time_idx
    ON public.skill_evidence (user_id, skill_id, occurred_at DESC);
CREATE INDEX skill_evidence_user_source_idx ON public.skill_evidence (user_id, source);
CREATE INDEX leetcode_submissions_user_accepted_idx
    ON public.leetcode_submissions (user_id, accepted_at DESC);
CREATE INDEX github_repos_user_status_idx ON public.github_repos (user_id, status);
CREATE INDEX repo_files_user_repo_idx ON public.repo_files (user_id, repo_id);
CREATE INDEX chunks_user_source_idx ON public.chunks (user_id, source_type, source_id);
CREATE INDEX chunks_fts_idx ON public.chunks USING gin (fts);
CREATE INDEX chunks_embedding_hnsw_idx
    ON public.chunks USING hnsw (embedding extensions.vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
CREATE INDEX drill_attempts_user_started_idx
    ON public.drill_attempts (user_id, started_at DESC);
CREATE INDEX revision_cards_user_due_idx ON public.revision_cards (user_id, due_at);
CREATE INDEX revision_reviews_user_card_time_idx
    ON public.revision_reviews (user_id, card_id, reviewed_at DESC);
CREATE INDEX daily_plans_user_date_idx ON public.daily_plans (user_id, plan_date DESC);
CREATE INDEX plan_items_user_plan_idx ON public.plan_items (user_id, plan_id);
CREATE INDEX mock_sessions_user_created_idx ON public.mock_sessions (user_id, created_at DESC);
CREATE INDEX mock_messages_user_session_idx
    ON public.mock_messages (user_id, session_id, created_at);
CREATE INDEX companies_user_deadline_idx ON public.companies (user_id, deadline);
CREATE INDEX company_skills_user_company_idx ON public.company_skills (user_id, company_id);
CREATE INDEX agent_runs_user_created_idx ON public.agent_runs (user_id, created_at DESC);
CREATE INDEX approvals_user_status_expiry_idx
    ON public.approvals (user_id, status, expires_at);
CREATE INDEX notifications_user_due_idx
    ON public.notifications (user_id, due_at) WHERE read_at IS NULL;
CREATE INDEX sync_jobs_user_status_idx ON public.sync_jobs (user_id, status);
CREATE INDEX llm_usage_user_day_idx ON public.llm_usage (user_id, day DESC);

CREATE FUNCTION public.prevent_append_only_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    RAISE EXCEPTION 'Append-only records cannot be changed; append a correction event.'
        USING ERRCODE = '55000';
END;
$$;

CREATE FUNCTION public.validate_skill_evidence_insert()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    prior_user_id uuid;
    prior_skill_id uuid;
BEGIN
    PERFORM pg_catalog.pg_advisory_xact_lock(
        pg_catalog.hashtextextended(NEW.user_id::text || ':' || NEW.skill_id::text, 0)
    );

    IF NEW.supersedes_id IS NOT NULL THEN
        SELECT user_id, skill_id
          INTO prior_user_id, prior_skill_id
          FROM public.skill_evidence
         WHERE id = NEW.supersedes_id
         FOR KEY SHARE;

        IF NOT FOUND
           OR prior_user_id <> NEW.user_id
           OR prior_skill_id <> NEW.skill_id THEN
            RAISE EXCEPTION 'A correction must supersede evidence for the same user and skill.'
                USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER skill_evidence_validate_insert
BEFORE INSERT ON public.skill_evidence
FOR EACH ROW EXECUTE FUNCTION public.validate_skill_evidence_insert();

CREATE TRIGGER skill_evidence_append_only
BEFORE UPDATE OR DELETE ON public.skill_evidence
FOR EACH ROW EXECUTE FUNCTION public.prevent_append_only_mutation();

CREATE TRIGGER revision_reviews_append_only
BEFORE UPDATE OR DELETE ON public.revision_reviews
FOR EACH ROW EXECUTE FUNCTION public.prevent_append_only_mutation();

CREATE FUNCTION public.refresh_user_skill_summary()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    skill_half_life integer;
    next_alpha double precision;
    next_beta double precision;
    next_count integer;
    latest_evidence timestamptz;
    computed_time timestamptz := statement_timestamp();
BEGIN
    SELECT half_life_days
      INTO skill_half_life
      FROM public.skills
     WHERE id = NEW.skill_id;

    SELECT
        2 + COALESCE(SUM(e.weight * e.score * power(
            0.5,
            GREATEST(0, extract(epoch FROM (computed_time - e.occurred_at)) / 86400)
                / skill_half_life
        )), 0),
        2 + COALESCE(SUM(e.weight * (1 - e.score) * power(
            0.5,
            GREATEST(0, extract(epoch FROM (computed_time - e.occurred_at)) / 86400)
                / skill_half_life
        )), 0),
        COUNT(*)::integer,
        MAX(e.occurred_at)
      INTO next_alpha, next_beta, next_count, latest_evidence
      FROM public.skill_evidence AS e
     WHERE e.user_id = NEW.user_id
       AND e.skill_id = NEW.skill_id
       AND NOT EXISTS (
           SELECT 1
             FROM public.skill_evidence AS correction
            WHERE correction.supersedes_id = e.id
       );

    INSERT INTO public.user_skills (
        user_id,
        skill_id,
        alpha,
        beta,
        proficiency,
        confidence,
        evidence_count,
        last_evidence_at,
        computed_at,
        model_version,
        updated_at
    )
    VALUES (
        NEW.user_id,
        NEW.skill_id,
        next_alpha,
        next_beta,
        next_alpha / (next_alpha + next_beta),
        1 - exp(-GREATEST(0, next_alpha + next_beta - 4) / 6),
        next_count,
        latest_evidence,
        computed_time,
        'beta-v1',
        computed_time
    )
    ON CONFLICT (user_id, skill_id) DO UPDATE
       SET alpha = EXCLUDED.alpha,
           beta = EXCLUDED.beta,
           proficiency = EXCLUDED.proficiency,
           confidence = EXCLUDED.confidence,
           evidence_count = EXCLUDED.evidence_count,
           last_evidence_at = EXCLUDED.last_evidence_at,
           computed_at = EXCLUDED.computed_at,
           model_version = EXCLUDED.model_version,
           updated_at = EXCLUDED.updated_at;

    RETURN NEW;
END;
$$;

CREATE TRIGGER skill_evidence_refresh_summary
AFTER INSERT ON public.skill_evidence
FOR EACH ROW EXECUTE FUNCTION public.refresh_user_skill_summary();

CREATE FUNCTION public.validate_plan_item_completion()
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

CREATE TRIGGER plan_item_completion_guard
BEFORE UPDATE OF status, completed_at ON public.plan_items
FOR EACH ROW EXECUTE FUNCTION public.validate_plan_item_completion();

CREATE VIEW public.user_skill_status
WITH (security_invoker = true)
AS
SELECT
    user_skills.user_id,
    user_skills.skill_id,
    skills.slug AS skill_slug,
    skills.name AS skill_name,
    skills.category,
    user_skills.claimed_level,
    user_skills.claimed_at,
    CASE WHEN user_skills.evidence_count = 0 THEN NULL
         ELSE decayed.alpha / (decayed.alpha + decayed.beta)
    END AS proficiency,
    CASE WHEN user_skills.evidence_count = 0 THEN 0
         ELSE 1 - exp(-GREATEST(0, decayed.alpha + decayed.beta - 4) / 6)
    END AS confidence,
    user_skills.evidence_count,
    user_skills.last_evidence_at,
    user_skills.model_version,
    CASE
        WHEN user_skills.claimed_level IS NULL
          OR user_skills.evidence_count = 0
          OR 1 - exp(-GREATEST(0, decayed.alpha + decayed.beta - 4) / 6) < 0.6
        THEN NULL
        ELSE user_skills.claimed_level / 5.0
             - decayed.alpha / (decayed.alpha + decayed.beta)
    END AS claimed_minus_demonstrated_gap
FROM public.user_skills
JOIN public.skills ON skills.id = user_skills.skill_id
CROSS JOIN LATERAL (
    SELECT
        2 + (user_skills.alpha - 2) * power(
            0.5,
            GREATEST(0, extract(epoch FROM (
                statement_timestamp() - user_skills.computed_at
            )) / 86400) / skills.half_life_days
        ) AS alpha,
        2 + (user_skills.beta - 2) * power(
            0.5,
            GREATEST(0, extract(epoch FROM (
                statement_timestamp() - user_skills.computed_at
            )) / 86400) / skills.half_life_days
        ) AS beta
) AS decayed;

CREATE FUNCTION public.hybrid_search(
    query_text text,
    query_embedding extensions.vector(768),
    match_count integer,
    user_id_filter uuid,
    source_filter text DEFAULT NULL
)
RETURNS TABLE (
    chunk_id uuid,
    source_type text,
    source_id uuid,
    path text,
    start_line integer,
    end_line integer,
    content text,
    rrf_score double precision
)
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = ''
AS $$
    WITH fts_candidates AS (
        SELECT
            c.id,
            pg_catalog.ts_rank_cd(
                c.fts,
                pg_catalog.websearch_to_tsquery('english', query_text)
            ) AS rank
        FROM public.chunks AS c
        WHERE c.user_id = user_id_filter
          AND (source_filter IS NULL OR c.source_type = source_filter)
          AND c.fts @@ pg_catalog.websearch_to_tsquery('english', query_text)
        ORDER BY rank DESC, c.id
        LIMIT GREATEST(1, LEAST(match_count, 100))
    ),
    vector_candidates AS (
        SELECT c.id, c.embedding OPERATOR(extensions.<=>) query_embedding AS distance
        FROM public.chunks AS c
        WHERE c.user_id = user_id_filter
          AND (source_filter IS NULL OR c.source_type = source_filter)
          AND c.embedding IS NOT NULL
        ORDER BY distance ASC, c.id
        LIMIT GREATEST(1, LEAST(match_count, 100))
    ),
    fts_ranked AS (
        SELECT id, pg_catalog.row_number() OVER (ORDER BY rank DESC, id) AS position
        FROM fts_candidates
    ),
    vector_ranked AS (
        SELECT id, pg_catalog.row_number() OVER (ORDER BY distance ASC, id) AS position
        FROM vector_candidates
    ),
    reciprocal_rank AS (
        SELECT
            COALESCE(fts_ranked.id, vector_ranked.id) AS id,
            COALESCE(1.0 / (50 + fts_ranked.position), 0)
                + COALESCE(1.0 / (50 + vector_ranked.position), 0) AS score
        FROM fts_ranked
        FULL OUTER JOIN vector_ranked USING (id)
    )
    SELECT
        c.id,
        c.source_type,
        c.source_id,
        c.path,
        c.start_line,
        c.end_line,
        c.content,
        reciprocal_rank.score
    FROM reciprocal_rank
    JOIN public.chunks AS c ON c.id = reciprocal_rank.id
    ORDER BY reciprocal_rank.score DESC
    LIMIT GREATEST(1, LEAST(match_count, 100));
$$;

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.target_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.skill_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leetcode_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leetcode_submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.github_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.github_repos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.repo_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.problems ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.drill_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.revision_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.revision_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.daily_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.plan_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mock_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mock_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.companies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.company_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.approvals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sync_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.llm_usage ENABLE ROW LEVEL SECURITY;

CREATE POLICY skills_read_authenticated ON public.skills
    FOR SELECT TO authenticated USING (true);
CREATE POLICY problems_read_authenticated ON public.problems
    FOR SELECT TO authenticated USING (true);

DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'profiles',
        'target_roles',
        'user_skills',
        'skill_evidence',
        'leetcode_accounts',
        'leetcode_submissions',
        'github_repos',
        'repo_files',
        'chunks',
        'drill_attempts',
        'revision_cards',
        'revision_reviews',
        'daily_plans',
        'plan_items',
        'mock_sessions',
        'mock_messages',
        'companies',
        'company_skills',
        'agent_runs',
        'approvals',
        'notifications',
        'sync_jobs',
        'llm_usage'
    ] LOOP
        EXECUTE pg_catalog.format(
            'CREATE POLICY %I ON public.%I FOR SELECT TO authenticated USING ((select auth.uid()) = user_id)',
            table_name || '_select_own',
            table_name
        );
    END LOOP;
END;
$$;

CREATE POLICY profiles_insert_own ON public.profiles
    FOR INSERT TO authenticated WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY profiles_update_own ON public.profiles
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

CREATE POLICY target_roles_insert_own ON public.target_roles
    FOR INSERT TO authenticated WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY target_roles_update_own ON public.target_roles
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY target_roles_delete_own ON public.target_roles
    FOR DELETE TO authenticated USING ((select auth.uid()) = user_id);

CREATE POLICY user_skills_insert_own ON public.user_skills
    FOR INSERT TO authenticated WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY user_skills_update_own ON public.user_skills
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

CREATE POLICY revision_reviews_insert_own ON public.revision_reviews
    FOR INSERT TO authenticated WITH CHECK ((select auth.uid()) = user_id);

CREATE POLICY daily_plans_insert_own ON public.daily_plans
    FOR INSERT TO authenticated WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY daily_plans_update_own ON public.daily_plans
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

CREATE POLICY plan_items_insert_own ON public.plan_items
    FOR INSERT TO authenticated WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY plan_items_update_own ON public.plan_items
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY plan_items_delete_own ON public.plan_items
    FOR DELETE TO authenticated USING ((select auth.uid()) = user_id);

CREATE POLICY companies_insert_own ON public.companies
    FOR INSERT TO authenticated WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY companies_update_own ON public.companies
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);
CREATE POLICY companies_delete_own ON public.companies
    FOR DELETE TO authenticated USING ((select auth.uid()) = user_id);

CREATE POLICY approvals_update_own ON public.approvals
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

CREATE POLICY notifications_update_own ON public.notifications
    FOR UPDATE TO authenticated
    USING ((select auth.uid()) = user_id)
    WITH CHECK ((select auth.uid()) = user_id);

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
GRANT USAGE ON SCHEMA public TO authenticated, service_role;

GRANT SELECT ON public.skills TO authenticated;
GRANT SELECT, INSERT ON public.profiles TO authenticated;
GRANT UPDATE (
    display_name,
    avatar_url,
    timezone,
    target_graduation_year,
    onboarding_step,
    settings
) ON public.profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.target_roles TO authenticated;
GRANT SELECT ON public.user_skills TO authenticated;
GRANT INSERT (user_id, skill_id, claimed_level, claimed_at)
    ON public.user_skills TO authenticated;
GRANT UPDATE (claimed_level, claimed_at, updated_at) ON public.user_skills TO authenticated;
GRANT SELECT ON public.skill_evidence TO authenticated;
GRANT SELECT ON public.leetcode_accounts, public.leetcode_submissions TO authenticated;
GRANT SELECT ON public.github_repos, public.repo_files, public.chunks TO authenticated;
GRANT SELECT (
    id, slug, title, difficulty, tags, prompt_md, starter_code, source, leetcode_slug, created_at
) ON public.problems TO authenticated;
GRANT SELECT ON public.drill_attempts, public.revision_cards, public.revision_reviews TO authenticated;
GRANT INSERT ON public.revision_reviews TO authenticated;
GRANT SELECT ON public.daily_plans, public.plan_items TO authenticated;
GRANT INSERT (user_id, plan_date, items, generated_by, rationale, status)
    ON public.daily_plans TO authenticated;
GRANT UPDATE (items, generated_by, rationale, status, updated_at)
    ON public.daily_plans TO authenticated;
GRANT INSERT (
    user_id, plan_id, kind, ref_id, title, est_minutes, priority_score, rationale
) ON public.plan_items TO authenticated;
GRANT UPDATE (status, completed_at) ON public.plan_items TO authenticated;
GRANT DELETE ON public.plan_items TO authenticated;
GRANT SELECT ON public.mock_sessions, public.mock_messages TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.companies TO authenticated;
GRANT SELECT ON public.company_skills, public.agent_runs, public.approvals TO authenticated;
GRANT UPDATE (status, decided_at) ON public.approvals TO authenticated;
GRANT SELECT ON public.notifications TO authenticated;
GRANT UPDATE (read_at) ON public.notifications TO authenticated;
GRANT SELECT ON public.sync_jobs, public.llm_usage TO authenticated;
GRANT SELECT ON public.user_skill_status TO authenticated;
REVOKE ALL ON FUNCTION public.hybrid_search(
    text, extensions.vector, integer, uuid, text
) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.hybrid_search(
    text, extensions.vector, integer, uuid, text
) TO authenticated, service_role;
GRANT ALL ON ALL TABLES IN SCHEMA public TO service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO service_role;

INSERT INTO storage.buckets (id, name, public)
VALUES ('user-files', 'user-files', false)
ON CONFLICT (id) DO UPDATE SET public = false;

CREATE POLICY user_files_read_own ON storage.objects
    FOR SELECT TO authenticated
    USING (
        bucket_id = 'user-files'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );
CREATE POLICY user_files_insert_own ON storage.objects
    FOR INSERT TO authenticated
    WITH CHECK (
        bucket_id = 'user-files'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );
CREATE POLICY user_files_delete_own ON storage.objects
    FOR DELETE TO authenticated
    USING (
        bucket_id = 'user-files'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );
