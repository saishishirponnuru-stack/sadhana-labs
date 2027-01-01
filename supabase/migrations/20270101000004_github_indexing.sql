BEGIN;

ALTER TABLE public.github_connections
    ADD CONSTRAINT github_connections_encrypted_pat_version
        CHECK (encrypted_pat ~ '^v1:[A-Za-z0-9_-]+={0,2}$');

ALTER TABLE public.repo_files
    ADD CONSTRAINT repo_files_path_length
        CHECK (length(path) BETWEEN 1 AND 1024);

ALTER TABLE public.chunks
    ADD CONSTRAINT chunks_repo_content_limit
        CHECK (source_type != 'repo' OR length(content) <= 12000),
    ADD CONSTRAINT chunks_repo_path_length
        CHECK (source_type != 'repo' OR length(path) BETWEEN 1 AND 1024);

CREATE INDEX chunks_user_repo_idx
    ON public.chunks (user_id, repo_id, path)
    WHERE source_type = 'repo';
CREATE INDEX sync_jobs_github_active_idx
    ON public.sync_jobs (user_id, created_at DESC)
    WHERE kind = 'github' AND status IN ('queued', 'running');

CREATE FUNCTION public.hybrid_search_repo(
    query_text text,
    query_embedding extensions.vector(768),
    match_count integer,
    user_id_filter uuid,
    repo_id_filter uuid DEFAULT NULL
)
RETURNS TABLE (
    chunk_id uuid,
    repo_id uuid,
    owner text,
    name text,
    path text,
    start_line integer,
    end_line integer,
    content text,
    rrf_score double precision,
    source_sha text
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
          AND c.source_type = 'repo'
          AND (repo_id_filter IS NULL OR c.repo_id = repo_id_filter)
          AND c.fts @@ pg_catalog.websearch_to_tsquery('english', query_text)
        ORDER BY rank DESC, c.id
        LIMIT GREATEST(1, LEAST(match_count, 100))
    ),
    vector_candidates AS (
        SELECT c.id, c.embedding OPERATOR(extensions.<=>) query_embedding AS distance
        FROM public.chunks AS c
        WHERE c.user_id = user_id_filter
          AND c.source_type = 'repo'
          AND (repo_id_filter IS NULL OR c.repo_id = repo_id_filter)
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
        c.repo_id,
        repo.owner,
        repo.name,
        c.path,
        c.start_line,
        c.end_line,
        c.content,
        reciprocal_rank.score,
        c.source_sha
    FROM reciprocal_rank
    JOIN public.chunks AS c ON c.id = reciprocal_rank.id
    JOIN public.github_repos AS repo
      ON repo.id = c.repo_id AND repo.user_id = c.user_id
    WHERE c.user_id = user_id_filter
      AND c.source_type = 'repo'
      AND (repo_id_filter IS NULL OR c.repo_id = repo_id_filter)
    ORDER BY reciprocal_rank.score DESC
    LIMIT GREATEST(1, LEAST(match_count, 100));
$$;

REVOKE ALL ON FUNCTION public.hybrid_search_repo(
    text, extensions.vector, integer, uuid, uuid
) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.hybrid_search_repo(
    text, extensions.vector, integer, uuid, uuid
) TO service_role;
REVOKE ALL ON TABLE public.github_connections FROM anon, authenticated;

COMMIT;
