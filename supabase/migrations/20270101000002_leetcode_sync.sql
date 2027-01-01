BEGIN;

INSERT INTO public.skills (slug, name, category, half_life_days)
VALUES (
    'dsa-problem-solving',
    'DSA Problem Solving',
    'dsa',
    60
)
ON CONFLICT (slug) DO NOTHING;

CREATE INDEX IF NOT EXISTS leetcode_submissions_user_slug_accepted_idx
    ON public.leetcode_submissions (user_id, title_slug, accepted_at DESC);

CREATE UNIQUE INDEX IF NOT EXISTS sync_jobs_one_active_leetcode_per_user_idx
    ON public.sync_jobs (user_id)
    WHERE kind = 'leetcode' AND status IN ('queued', 'running');

CREATE INDEX IF NOT EXISTS sync_jobs_user_kind_created_idx
    ON public.sync_jobs (user_id, kind, created_at DESC);

COMMIT;
