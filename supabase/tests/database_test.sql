BEGIN;

CREATE EXTENSION IF NOT EXISTS pgtap WITH SCHEMA extensions;
SET LOCAL search_path = extensions, public;

SELECT plan(33);

SET LOCAL ROLE service_role;

INSERT INTO public.skill_evidence (
    id,
    user_id,
    skill_id,
    source,
    score,
    weight,
    difficulty,
    integrity_flags,
    source_ref,
    occurred_at,
    idempotency_key
)
VALUES (
    '10000000-0000-4000-8000-000000000001',
    '00000000-0000-4000-8000-000000000001',
    (SELECT id FROM public.skills WHERE slug = 'dsa-arrays-hashing'),
    'drill',
    1,
    0.8,
    'medium',
    '{"test_fixture":true}'::jsonb,
    'pgTap:demo-drill',
    now(),
    'pgTap:demo-drill'
);

INSERT INTO public.skill_evidence (
    id,
    user_id,
    skill_id,
    source,
    score,
    weight,
    difficulty,
    integrity_flags,
    source_ref,
    occurred_at,
    supersedes_id,
    idempotency_key
)
VALUES (
    '10000000-0000-4000-8000-000000000002',
    '00000000-0000-4000-8000-000000000001',
    (SELECT id FROM public.skills WHERE slug = 'dsa-arrays-hashing'),
    'drill',
    0,
    0.8,
    'medium',
    '{"test_fixture":true,"correction":true}'::jsonb,
    'pgTap:demo-drill-correction',
    now(),
    '10000000-0000-4000-8000-000000000001',
    'pgTap:demo-drill-correction'
);

INSERT INTO public.chunks (
    id,
    user_id,
    source_type,
    source_id,
    path,
    content,
    content_hash
)
VALUES (
    '30000000-0000-4000-8000-000000000001',
    '00000000-0000-4000-8000-000000000001',
    'jd',
    '40000000-0000-4000-8000-000000000001',
    'demo-jd.txt',
    'Evidence-backed array and hashing practice requirements.',
    'pgTap-fixture'
);

INSERT INTO public.github_repos (
    id, user_id, owner, name, default_branch, status
)
VALUES (
    '90000000-0000-4000-8000-000000000001',
    '00000000-0000-4000-8000-000000000001',
    'demo-fixture',
    'authorized-retrieval',
    'main',
    'indexed'
);

INSERT INTO public.chunks (
    id,
    user_id,
    source_type,
    repo_id,
    path,
    start_line,
    end_line,
    content,
    content_hash,
    source_sha
)
VALUES (
    '30000000-0000-4000-8000-000000000002',
    '00000000-0000-4000-8000-000000000001',
    'repo',
    '90000000-0000-4000-8000-000000000001',
    'src/fixture.py',
    1,
    2,
    'Fixture-only authorized retrieval chunk.',
    'pgTap-repo-fixture',
    'pgTap-commit-fixture'
);

INSERT INTO public.daily_plans (
    id,
    user_id,
    plan_date,
    items,
    generated_by,
    rationale,
    status
)
VALUES (
    '50000000-0000-4000-8000-000000000001',
    '00000000-0000-4000-8000-000000000001',
    current_date,
    '[]'::jsonb,
    'deterministic',
    'DEMO pgTAP fixture',
    'active'
);

INSERT INTO public.plan_items (
    id,
    user_id,
    plan_id,
    kind,
    ref_id,
    title,
    est_minutes,
    priority_score,
    rationale
)
VALUES (
    '60000000-0000-4000-8000-000000000001',
    '00000000-0000-4000-8000-000000000001',
    '50000000-0000-4000-8000-000000000001',
    'revision',
    '70000000-0000-4000-8000-000000000001',
    'DEMO pgTAP revision fixture',
    15,
    0.25,
    'Test-only due revision.'
);

INSERT INTO public.drill_attempts (
    id,
    user_id,
    problem_id,
    code,
    status,
    judged,
    execution_count,
    finished_at
)
SELECT
    '80000000-0000-4000-8000-000000000001',
    '00000000-0000-4000-8000-000000000001',
    problem.id,
    'pass',
    'passed',
    false,
    1,
    now()
FROM public.problems AS problem
WHERE problem.slug = 'longest-rising-streak';

INSERT INTO public.plan_items (
    id,
    user_id,
    plan_id,
    kind,
    ref_id,
    title,
    est_minutes,
    priority_score,
    rationale
)
SELECT
    '60000000-0000-4000-8000-000000000002',
    '00000000-0000-4000-8000-000000000001',
    '50000000-0000-4000-8000-000000000001',
    'drill',
    problem.id,
    'DEMO pgTAP drill fixture',
    25,
    0.1,
    'Test-only authored drill.'
FROM public.problems AS problem
WHERE problem.slug = 'longest-rising-streak';

RESET ROLE;
SELECT set_config(
    'request.jwt.claim.sub',
    '00000000-0000-4000-8000-000000000001',
    true
);
SET LOCAL ROLE authenticated;

SELECT is(
    (SELECT count(*) FROM public.skill_evidence),
    2::bigint,
    'RLS exposes the complete DEMO evidence history, including the superseded event'
);
SELECT is(
    (SELECT count(*)
       FROM public.hybrid_search(
           'array hashing',
           NULL::extensions.vector(768),
           10,
           '00000000-0000-4000-8000-000000000001',
           'jd'
       )),
    1::bigint,
    'hybrid search returns an authorized matching chunk'
);
SELECT set_config(
    'request.jwt.claim.sub',
    '00000000-0000-4000-8000-000000000099',
    true
);
SELECT is(
    (SELECT count(*) FROM public.skill_evidence),
    0::bigint,
    'another authenticated subject cannot read DEMO evidence'
);
SELECT is(
    (SELECT count(*)
       FROM public.hybrid_search(
           'array hashing',
           NULL::extensions.vector(768),
           10,
           '00000000-0000-4000-8000-000000000001',
           'jd'
       )),
    0::bigint,
    'hybrid search cannot return another subject matching chunk'
);
SELECT set_config(
    'request.jwt.claim.sub',
    '00000000-0000-4000-8000-000000000001',
    true
);
SELECT is(
    (SELECT evidence_count FROM public.user_skill_status
      WHERE skill_slug = 'dsa-arrays-hashing'),
    1,
    'the evidence trigger refreshes the current evidence count'
);
SELECT ok(
    (SELECT proficiency < 0.5 FROM public.user_skill_status
      WHERE skill_slug = 'dsa-arrays-hashing'),
    'correction replaces the superseded success in the proficiency summary'
);
SELECT ok(
    NOT has_column_privilege('authenticated', 'public.problems', 'tests', 'SELECT'),
    'hidden problem tests are not selectable by authenticated users'
);
SELECT ok(
    NOT has_function_privilege(
        'anon',
        'public.hybrid_search(text,extensions.vector,integer,uuid,text)',
        'EXECUTE'
    ),
    'anonymous users cannot execute hybrid search'
);
SELECT throws_ok(
    $$INSERT INTO public.skill_evidence (
        user_id, skill_id, source, score, weight, difficulty, source_ref, occurred_at
    ) VALUES (
        '00000000-0000-4000-8000-000000000001',
        (SELECT id FROM public.skills WHERE slug = 'dsa-arrays-hashing'),
        'drill', 1, 0.8, 'medium', 'pgTap:unauthorized-write', now()
    )$$,
    '42501',
    NULL,
    'authenticated users cannot write evidence directly'
);
SELECT throws_ok(
    $$UPDATE public.plan_items
         SET status = 'completed', completed_at = now()
       WHERE id = '60000000-0000-4000-8000-000000000001'$$,
    '23514',
    'A plan item can only be completed after its linked activity is completed.',
    'users cannot complete a plan item without its linked activity'
);
SELECT throws_ok(
    $$UPDATE public.plan_items
         SET status = 'completed', completed_at = now()
       WHERE id = '60000000-0000-4000-8000-000000000002'$$,
    '23514',
    'A plan item can only be completed after its linked activity is completed.',
    'visible-test success cannot complete a drill plan item without a judged pass'
);

RESET ROLE;
SET LOCAL ROLE service_role;

SELECT throws_ok(
    $$UPDATE public.skill_evidence
         SET score = 1
       WHERE id = '10000000-0000-4000-8000-000000000002'$$,
    '55000',
    'Append-only records cannot be changed; append a correction event.',
    'append-only evidence cannot be updated'
);
SELECT throws_ok(
    $$DELETE FROM public.skill_evidence
       WHERE id = '10000000-0000-4000-8000-000000000002'$$,
    '55000',
    'Append-only records cannot be changed; append a correction event.',
    'append-only evidence cannot be deleted'
);
SELECT throws_ok(
    $$INSERT INTO public.skill_evidence (
        user_id, skill_id, source, score, weight, difficulty, source_ref,
        occurred_at, supersedes_id
    ) VALUES (
        '00000000-0000-4000-8000-000000000001',
        (SELECT id FROM public.skills WHERE slug = 'dsa-trees'),
        'drill', 1, 0.8, 'medium', 'pgTap:cross-skill-correction', now(),
        '10000000-0000-4000-8000-000000000001'
    )$$,
    '23514',
    'A correction must supersede evidence for the same user and skill.',
    'corrections cannot point to a different skill'
);
SELECT throws_ok(
    $$INSERT INTO public.skill_evidence (
        user_id, skill_id, source, score, weight, difficulty, source_ref,
        occurred_at, idempotency_key
    ) VALUES (
        '00000000-0000-4000-8000-000000000001',
        (SELECT id FROM public.skills WHERE slug = 'dsa-arrays-hashing'),
        'drill', 1, 0.8, 'medium', 'pgTap:duplicate-idempotency', now(),
        'pgTap:demo-drill-correction'
    )$$,
    '23505',
    NULL,
    'idempotency keys prevent duplicate evidence events'
);

SELECT ok(
    (SELECT count(*) >= 24
       FROM pg_class
      WHERE relnamespace = 'public'::regnamespace
        AND relkind = 'r'
        AND relrowsecurity),
    'row-level security is enabled across the public product tables'
);
SELECT ok(
    NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'skill_evidence'
          AND 'authenticated' = ANY(roles)
          AND cmd IN ('UPDATE', 'DELETE', 'ALL')
    ),
    'authenticated users have no evidence update or delete policy'
);
SELECT ok(
    EXISTS (
        SELECT 1 FROM public.skills WHERE slug = 'dsa-problem-solving' AND is_active
    ),
    'the LeetCode evidence destination exists in the global skill taxonomy'
);
SELECT ok(
    NOT has_table_privilege('authenticated', 'public.leetcode_submissions', 'INSERT')
      AND NOT has_table_privilege('authenticated', 'public.skill_evidence', 'INSERT'),
    'authenticated clients cannot forge synced submissions or evidence rows'
);
SELECT ok(
    NOT has_table_privilege('authenticated', 'public.sync_jobs', 'INSERT')
      AND NOT has_table_privilege('authenticated', 'public.sync_jobs', 'UPDATE'),
    'sync jobs can only be created and processed by the trusted API'
);
SELECT ok(
    to_regclass('public.leetcode_submissions_user_slug_accepted_idx') IS NOT NULL
      AND to_regclass('public.sync_jobs_one_active_leetcode_per_user_idx') IS NOT NULL,
    'LeetCode lookups and one-active-job-per-user are indexed'
);
SELECT ok(
    to_regclass('public.sync_jobs_user_kind_created_idx') IS NOT NULL,
    'per-user sync-job history is indexed by kind and creation time'
);
SELECT ok(
    (SELECT count(*) >= 30
       FROM public.problems
      WHERE source = 'authored'),
    'the authored DSA bank contains at least 30 problems'
);
SELECT ok(
    NOT EXISTS (
        SELECT 1
        FROM public.problems
        WHERE source = 'authored'
          AND (
              jsonb_array_length(tests -> 'visible') = 0
              OR jsonb_array_length(tests -> 'hidden') = 0
              OR jsonb_array_length(hints) = 0
              OR length(trim(solution_md)) = 0
          )
    ),
    'every authored problem has visible and hidden tests, hints, and a solution'
);
SELECT ok(
    NOT has_column_privilege('authenticated', 'public.problems', 'hints', 'SELECT')
      AND NOT has_column_privilege('authenticated', 'public.problems', 'solution_md', 'SELECT'),
    'authenticated clients cannot directly read hints or solutions'
);
SELECT has_function(
    'public',
    'hybrid_search_repo',
    ARRAY['text', 'extensions.vector', 'integer', 'uuid', 'uuid'],
    'repository hybrid search is available to the trusted index API'
);
SELECT ok(
    NOT has_function_privilege(
        'authenticated',
        'public.hybrid_search_repo(text,extensions.vector,integer,uuid,uuid)',
        'EXECUTE'
    )
      AND NOT has_function_privilege(
        'anon',
        'public.hybrid_search_repo(text,extensions.vector,integer,uuid,uuid)',
        'EXECUTE'
    ),
    'authenticated and anonymous clients cannot invoke repository hybrid search'
);
SELECT ok(
    NOT has_table_privilege('authenticated', 'public.github_connections', 'SELECT')
      AND NOT has_table_privilege('authenticated', 'public.github_connections', 'UPDATE'),
    'GitHub token envelopes are inaccessible to authenticated SQL clients'
);
SELECT ok(
    (
        SELECT length(function_definition)
             - length(replace(function_definition, 'c.user_id = user_id_filter', ''))
             >= 2 * length('c.user_id = user_id_filter')
           AND length(function_definition)
             - length(replace(function_definition, 'c.repo_id = repo_id_filter', ''))
             >= 2 * length('c.repo_id = repo_id_filter')
        FROM (
            SELECT pg_get_functiondef(
                'public.hybrid_search_repo(text,extensions.vector,integer,uuid,uuid)'
                    ::regprocedure
            ) AS function_definition
        ) AS definition
    ),
    'both ranked candidate sets filter user and selected repository before LIMIT'
);
SELECT is(
    (
        SELECT count(*)
        FROM public.hybrid_search_repo(
            'authorized retrieval',
            NULL::extensions.vector(768),
            10,
            '00000000-0000-4000-8000-000000000001',
            '90000000-0000-4000-8000-000000000001'
        )
    ),
    1::bigint,
    'repo-filtered hybrid search returns the matching owned fixture chunk'
);
SELECT is(
    (
        SELECT count(*)
        FROM public.hybrid_search_repo(
            'authorized retrieval',
            NULL::extensions.vector(768),
            10,
            '00000000-0000-4000-8000-000000000001',
            '90000000-0000-4000-8000-000000000099'
        )
    ),
    0::bigint,
    'repo-filtered hybrid search does not return a different repository'
);
SELECT is(
    (
        SELECT count(*)
        FROM public.hybrid_search_repo(
            'authorized retrieval',
            NULL::extensions.vector(768),
            10,
            '00000000-0000-4000-8000-000000000099',
            NULL
        )
    ),
    0::bigint,
    'user-filtered hybrid search does not return another user chunk'
);
SELECT throws_ok(
    $$INSERT INTO public.github_connections (user_id, encrypted_pat, expires_at)
      VALUES (
        '00000000-0000-4000-8000-000000000001',
        'github_pat_plaintext_fixture',
        now() + interval '30 days'
      )$$,
    '23514',
    NULL,
    'plaintext GitHub tokens cannot be persisted in the encrypted-token column'
);

SELECT * FROM finish();
ROLLBACK;
