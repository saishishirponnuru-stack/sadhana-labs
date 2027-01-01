from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.github import GitHubIndexStats, IndexedChunk, RepositoryFile


class GitHubRepositoryError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class GitHubRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save_connection(
        self,
        user_id: UUID,
        encrypted_pat: str,
        expires_at: datetime,
    ) -> None:
        await self.session.execute(
            text(
                """
                INSERT INTO public.github_connections (
                    user_id, encrypted_pat, expires_at, granted_scopes
                )
                VALUES (:user_id, :encrypted_pat, :expires_at, '{}')
                ON CONFLICT (user_id) DO UPDATE
                    SET encrypted_pat = EXCLUDED.encrypted_pat,
                        expires_at = EXCLUDED.expires_at,
                        granted_scopes = '{}',
                        updated_at = now()
                """
            ),
            {
                "user_id": user_id,
                "encrypted_pat": encrypted_pat,
                "expires_at": expires_at,
            },
        )

    async def connection(self, user_id: UUID) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """
                SELECT encrypted_pat, expires_at
                FROM public.github_connections
                WHERE user_id = :user_id AND expires_at > now()
                """
            ),
            {"user_id": user_id},
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise GitHubRepositoryError(
                404,
                "github_not_connected",
                "Connect a valid GitHub token before using repository access.",
            )
        return dict(row)

    async def connection_status(self, user_id: UUID) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """
                SELECT expires_at, expires_at > now() AS usable
                FROM public.github_connections
                WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id},
        )
        row = result.mappings().one_or_none()
        if row is None:
            return {"connected": False, "expires_at": None}
        return {
            "connected": bool(row["usable"]),
            "expires_at": row["expires_at"],
        }

    async def selected_repositories(self, user_id: UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT
                    id, owner, name, default_branch, indexed_sha, status,
                    last_indexed_at, file_count, chunk_count, excluded_count,
                    created_at, updated_at
                FROM public.github_repos
                WHERE user_id = :user_id AND status != 'disconnected'
                ORDER BY owner, name
                """
            ),
            {"user_id": user_id},
        )
        return [dict(row) for row in result.mappings().all()]

    async def select_repository(
        self,
        user_id: UUID,
        *,
        owner: str,
        name: str,
        default_branch: str | None,
    ) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """
                INSERT INTO public.github_repos (
                    user_id, owner, name, default_branch, status
                )
                VALUES (:user_id, :owner, :name, :default_branch, 'connected')
                ON CONFLICT (user_id, owner, name) DO UPDATE
                    SET default_branch = EXCLUDED.default_branch,
                        status = CASE
                            WHEN public.github_repos.status = 'indexed'
                                THEN public.github_repos.status
                            ELSE 'connected'
                        END,
                        updated_at = now()
                RETURNING
                    id, owner, name, default_branch, indexed_sha, status,
                    last_indexed_at, file_count, chunk_count, excluded_count,
                    created_at, updated_at
                """
            ),
            {
                "user_id": user_id,
                "owner": owner,
                "name": name,
                "default_branch": default_branch,
            },
        )
        row = result.mappings().one()
        return dict(row)

    async def get_repository(self, user_id: UUID, repo_id: UUID) -> dict[str, Any]:
        result = await self.session.execute(
            text(
                """
                SELECT id, owner, name, default_branch, indexed_sha, status
                FROM public.github_repos
                WHERE id = :repo_id AND user_id = :user_id
                  AND status != 'disconnected'
                """
            ),
            {"repo_id": repo_id, "user_id": user_id},
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise GitHubRepositoryError(
                404,
                "github_repository_not_found",
                "The selected repository is not connected.",
            )
        return dict(row)

    async def enqueue_index(self, user_id: UUID, repo_id: UUID) -> UUID:
        await self.get_repository(user_id, repo_id)
        active = await self.session.execute(
            text(
                """
                SELECT id, created_at
                FROM public.sync_jobs
                WHERE user_id = :user_id AND kind = 'github'
                  AND status IN ('queued', 'running')
                ORDER BY created_at DESC
                LIMIT 1
                """
            ),
            {"user_id": user_id},
        )
        row = active.mappings().one_or_none()
        if row is not None:
            if row["created_at"] > datetime.now(UTC) - timedelta(minutes=10):
                raise GitHubRepositoryError(
                    409,
                    "github_index_in_progress",
                    "A repository indexing job is already active.",
                )
            await self.session.execute(
                text(
                    """
                    UPDATE public.sync_jobs
                    SET status = 'failed', finished_at = now(), error = 'worker_timeout'
                    WHERE id = :job_id AND user_id = :user_id
                      AND kind = 'github' AND status IN ('queued', 'running')
                    """
                ),
                {"job_id": row["id"], "user_id": user_id},
            )
        result = await self.session.execute(
            text(
                """
                INSERT INTO public.sync_jobs (user_id, kind, status, stats)
                VALUES (
                    :user_id,
                    'github',
                    'queued',
                    jsonb_build_object('repo_id', :repo_id)
                )
                RETURNING id
                """
            ),
            {"user_id": user_id, "repo_id": str(repo_id)},
        )
        job_id: object = result.scalar_one()
        if not isinstance(job_id, UUID):
            raise RuntimeError("The GitHub indexing job did not return a UUID.")
        return job_id

    async def claim_index_job(self, user_id: UUID, job_id: UUID) -> UUID | None:
        result = await self.session.execute(
            text(
                """
                UPDATE public.sync_jobs
                   SET status = 'running', started_at = now(), error = NULL
                 WHERE id = :job_id AND user_id = :user_id
                   AND kind = 'github' AND status = 'queued'
                RETURNING stats ->> 'repo_id' AS repo_id
                """
            ),
            {"job_id": job_id, "user_id": user_id},
        )
        row = result.mappings().one_or_none()
        if row is None or not isinstance(row["repo_id"], str):
            return None
        try:
            return UUID(row["repo_id"])
        except ValueError:
            return None

    async def get_index_job(self, user_id: UUID, job_id: UUID) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT id, status, started_at, finished_at, error, stats, created_at
                FROM public.sync_jobs
                WHERE id = :job_id AND user_id = :user_id AND kind = 'github'
                """
            ),
            {"job_id": job_id, "user_id": user_id},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def indexed_files(
        self,
        user_id: UUID,
        repo_id: UUID,
    ) -> dict[str, dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT id, path, blob_sha, size, language, status
                FROM public.repo_files
                WHERE user_id = :user_id AND repo_id = :repo_id
                """
            ),
            {"user_id": user_id, "repo_id": repo_id},
        )
        return {row["path"]: dict(row) for row in result.mappings().all()}

    async def persist_index(
        self,
        *,
        user_id: UUID,
        repo_id: UUID,
        job_id: UUID,
        commit_sha: str,
        files: list[RepositoryFile],
        unchanged_paths: set[str],
        chunks: list[IndexedChunk],
        stats: GitHubIndexStats,
    ) -> None:
        existing = await self.indexed_files(user_id, repo_id)
        file_ids: dict[str, UUID] = {}
        current_paths = {file.path for file in files}
        for file in files:
            old = existing.get(file.path)
            if (
                file.path in unchanged_paths
                and old is not None
                and old["blob_sha"] == file.blob_sha
            ):
                file_ids[file.path] = old["id"]
                continue
            if old is not None:
                await self.session.execute(
                    text(
                        """
                        DELETE FROM public.chunks
                        WHERE user_id = :user_id AND repo_id = :repo_id
                          AND source_id = :source_id
                        """
                    ),
                    {
                        "user_id": user_id,
                        "repo_id": repo_id,
                        "source_id": old["id"],
                    },
                )
            result = await self.session.execute(
                text(
                    """
                    INSERT INTO public.repo_files (
                        user_id, repo_id, path, blob_sha, language, size, status
                    )
                    VALUES (
                        :user_id, :repo_id, :path, :blob_sha, :language, :size, :status
                    )
                    ON CONFLICT (repo_id, path) DO UPDATE
                        SET blob_sha = EXCLUDED.blob_sha,
                            language = EXCLUDED.language,
                            size = EXCLUDED.size,
                            status = EXCLUDED.status,
                            updated_at = now()
                    RETURNING id
                    """
                ),
                {
                    "user_id": user_id,
                    "repo_id": repo_id,
                    "path": file.path,
                    "blob_sha": file.blob_sha,
                    "language": file.language,
                    "size": file.size,
                    "status": file.status,
                },
            )
            file_ids[file.path] = result.scalar_one()

        for path, old in existing.items():
            if path in current_paths:
                continue
            await self.session.execute(
                text(
                    """
                    DELETE FROM public.chunks
                    WHERE user_id = :user_id AND repo_id = :repo_id
                      AND source_id = :source_id
                    """
                ),
                {"user_id": user_id, "repo_id": repo_id, "source_id": old["id"]},
            )
            await self.session.execute(
                text(
                    """
                    DELETE FROM public.repo_files
                    WHERE id = :file_id AND user_id = :user_id AND repo_id = :repo_id
                    """
                ),
                {"file_id": old["id"], "user_id": user_id, "repo_id": repo_id},
            )

        for chunk in chunks:
            source_id = file_ids.get(chunk.path)
            if source_id is None:
                raise RuntimeError("An indexed chunk does not reference a current file.")
            await self.session.execute(
                text(
                    """
                    INSERT INTO public.chunks (
                        user_id, source_type, repo_id, source_id, path, symbol,
                        start_line, end_line, content, content_hash, source_sha, embedding
                    )
                    VALUES (
                        :user_id, 'repo', :repo_id, :source_id, :path, :symbol,
                        :start_line, :end_line, :content, :content_hash, :source_sha,
                        CAST(:embedding AS extensions.vector(768))
                    )
                    ON CONFLICT DO NOTHING
                    """
                ),
                {
                    **chunk.model_dump(exclude={"embedding"}),
                    "user_id": user_id,
                    "repo_id": repo_id,
                    "source_id": source_id,
                    "embedding": _vector_literal(chunk.embedding),
                },
            )
        chunk_count_result = await self.session.execute(
            text(
                """
                SELECT count(*)::int
                FROM public.chunks
                WHERE user_id = :user_id AND repo_id = :repo_id
                  AND source_type = 'repo'
                """
            ),
            {"user_id": user_id, "repo_id": repo_id},
        )
        actual_chunk_count: int = int(chunk_count_result.scalar_one())
        completed_stats = stats.model_copy(
            update={"chunks_indexed": actual_chunk_count}
        )
        await self.session.execute(
            text(
                """
                UPDATE public.github_repos
                   SET indexed_sha = :commit_sha,
                       status = 'indexed',
                       last_indexed_at = now(),
                       file_count = :file_count,
                       chunk_count = :chunk_count,
                       excluded_count = :excluded_count,
                       updated_at = now()
                 WHERE id = :repo_id AND user_id = :user_id
                """
            ),
            {
                "commit_sha": commit_sha,
                "repo_id": repo_id,
                "user_id": user_id,
                "file_count": stats.files_indexed,
                "chunk_count": actual_chunk_count,
                "excluded_count": (
                    stats.excluded_secret
                    + stats.excluded_binary
                    + stats.excluded_size
                    + stats.skipped
                ),
            },
        )
        await self.session.execute(
            text(
                """
                UPDATE public.sync_jobs
                   SET status = 'completed', finished_at = now(), error = NULL,
                       stats = CAST(:stats AS jsonb)
                 WHERE id = :job_id AND user_id = :user_id
                   AND kind = 'github' AND status = 'running'
                """
            ),
            {
                "stats": json.dumps(completed_stats.model_dump(mode="json")),
                "job_id": job_id,
                "user_id": user_id,
            },
        )

    async def fail_index(
        self,
        user_id: UUID,
        job_id: UUID,
        repo_id: UUID | None,
        error_code: str,
    ) -> None:
        await self.session.execute(
            text(
                """
                UPDATE public.sync_jobs
                   SET status = 'failed', finished_at = now(), error = :error
                 WHERE id = :job_id AND user_id = :user_id
                   AND kind = 'github' AND status IN ('queued', 'running')
                """
            ),
            {"job_id": job_id, "user_id": user_id, "error": error_code[:64]},
        )
        if repo_id is not None:
            await self.session.execute(
                text(
                    """
                    UPDATE public.github_repos
                       SET status = 'error', updated_at = now()
                     WHERE id = :repo_id AND user_id = :user_id
                    """
                ),
                {"repo_id": repo_id, "user_id": user_id},
            )

    async def update_repository_status(
        self,
        user_id: UUID,
        repo_id: UUID,
        status: str,
    ) -> None:
        await self.session.execute(
            text(
                """
                UPDATE public.github_repos
                   SET status = :status, updated_at = now()
                 WHERE id = :repo_id AND user_id = :user_id
                """
            ),
            {"repo_id": repo_id, "user_id": user_id, "status": status},
        )

    async def remove_repository(self, user_id: UUID, repo_id: UUID) -> bool:
        result = await self.session.execute(
            text(
                """
                DELETE FROM public.github_repos
                WHERE id = :repo_id AND user_id = :user_id
                RETURNING id
                """
            ),
            {"repo_id": repo_id, "user_id": user_id},
        )
        return result.scalar_one_or_none() is not None

    async def disconnect(self, user_id: UUID) -> bool:
        await self.session.execute(
            text(
                """
                UPDATE public.sync_jobs
                   SET status = 'cancelled', finished_at = now()
                 WHERE user_id = :user_id AND kind = 'github'
                   AND status IN ('queued', 'running')
                """
            ),
            {"user_id": user_id},
        )
        deleted = await self.session.execute(
            text(
                "DELETE FROM public.github_connections "
                "WHERE user_id = :user_id RETURNING user_id"
            ),
            {"user_id": user_id},
        )
        await self.session.execute(
            text(
                """
                DELETE FROM public.github_repos
                WHERE user_id = :user_id
                """
            ),
            {"user_id": user_id},
        )
        return deleted.scalar_one_or_none() is not None

    async def hybrid_search(
        self,
        *,
        user_id: UUID,
        query: str,
        embedding: list[float],
        repo_id: UUID | None,
        match_count: int,
    ) -> list[dict[str, Any]]:
        result = await self.session.execute(
            text(
                """
                SELECT
                    chunk_id, repo_id, owner, name, path, start_line, end_line,
                    content, rrf_score, source_sha
                FROM public.hybrid_search_repo(
                    :query_text,
                    CAST(:query_embedding AS extensions.vector(768)),
                    :match_count,
                    :user_id,
                    :repo_id
                )
                """
            ),
            {
                "query_text": query,
                "query_embedding": _vector_literal(embedding),
                "match_count": match_count,
                "user_id": user_id,
                "repo_id": repo_id,
            },
        )
        return [dict(row) for row in result.mappings().all()]


def _vector_literal(values: list[float]) -> str:
    if len(values) != 768:
        raise ValueError("A search or chunk embedding must have 768 dimensions.")
    return "[" + ",".join(format(value, ".9g") for value in values) + "]"
