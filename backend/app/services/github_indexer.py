from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from app.domain.github import (
    MAX_REPOSITORY_BYTES,
    MAX_REPOSITORY_FILES,
    GitHubIndexStats,
    IndexedChunk,
    RepositoryFile,
    classify_file,
    language_for_path,
    split_source,
)
from app.providers.embeddings import EmbeddingProvider
from app.providers.github import GitHubProviderError, GitHubTree


class GitHubContentProvider(Protocol):
    async def get_default_tree(
        self,
        token: str,
        owner: str,
        name: str,
        default_branch: str,
    ) -> GitHubTree: ...

    async def get_file_content(
        self,
        token: str,
        owner: str,
        name: str,
        path: str,
        commit_sha: str,
    ) -> bytes: ...


@dataclass(frozen=True, slots=True)
class GitHubIndexPlan:
    commit_sha: str
    files: list[RepositoryFile]
    unchanged_paths: set[str]
    chunks: list[IndexedChunk]
    stats: GitHubIndexStats


class GitHubIndexer:
    def __init__(
        self,
        github: GitHubContentProvider,
        embeddings: EmbeddingProvider,
    ) -> None:
        self.github = github
        self.embeddings = embeddings

    async def prepare(
        self,
        *,
        repo: dict[str, Any],
        previous: dict[str, dict[str, Any]],
        token: str,
    ) -> GitHubIndexPlan:
        branch = repo.get("default_branch")
        if not isinstance(branch, str) or not branch:
            raise GitHubProviderError(
                "github_default_branch_missing",
                "The selected repository has no usable default branch.",
            )
        tree = await self.github.get_default_tree(
            token,
            str(repo["owner"]),
            str(repo["name"]),
            branch,
        )
        unchanged_paths: set[str] = set()
        file_records: list[RepositoryFile] = []
        source_chunks: list[dict[str, object]] = []
        bytes_considered = 0
        skipped_over_file_limit = max(0, len(tree.files) - MAX_REPOSITORY_FILES)
        files = tree.files[:MAX_REPOSITORY_FILES]

        for item in files:
            status = classify_file(item.path, item.size)
            if status == "indexed" and bytes_considered + item.size > MAX_REPOSITORY_BYTES:
                status = "excluded_size"
            if status == "indexed":
                bytes_considered += item.size
            old = previous.get(item.path)
            same_blob = old is not None and old.get("blob_sha") == item.blob_sha
            if old is not None and same_blob and old.get("status") != "indexed":
                status = old["status"]
            if old is not None and same_blob and status == "indexed":
                unchanged_paths.add(item.path)
            elif status == "indexed":
                content = await self.github.get_file_content(
                    token,
                    str(repo["owner"]),
                    str(repo["name"]),
                    item.path,
                    tree.commit_sha,
                )
                if len(content) != item.size:
                    raise GitHubProviderError(
                        "github_file_size_mismatch",
                        "GitHub file content did not match repository tree metadata.",
                    )
                status = classify_file(item.path, item.size, content)
                if status == "indexed":
                    try:
                        decoded = content.decode("utf-8")
                    except UnicodeDecodeError:
                        status = "excluded_binary"
                    else:
                        source_chunks.extend(
                            split_source(item.path, decoded, tree.commit_sha)
                        )
            file_records.append(
                RepositoryFile(
                    path=item.path,
                    blob_sha=item.blob_sha,
                    size=item.size,
                    language=language_for_path(item.path),
                    status=status,
                )
            )

        chunk_texts = [str(chunk["content"]) for chunk in source_chunks]
        vectors = await self.embeddings.embed(chunk_texts)
        if len(vectors) != len(source_chunks):
            raise RuntimeError("The embedding provider returned an incomplete batch.")
        chunks = [
            IndexedChunk(
                **chunk,
                embedding=vector,
            )
            for chunk, vector in zip(source_chunks, vectors, strict=True)
        ]
        counts = _file_counts(file_records)
        counts["skipped"] += skipped_over_file_limit
        stats = GitHubIndexStats(
            files_seen=len(tree.files),
            files_indexed=counts["indexed"],
            chunks_indexed=len(chunks),
            excluded_secret=counts["excluded_secret"],
            excluded_binary=counts["excluded_binary"],
            excluded_size=counts["excluded_size"],
            skipped=counts["skipped"],
        )
        return GitHubIndexPlan(
            commit_sha=tree.commit_sha,
            files=file_records,
            unchanged_paths=unchanged_paths,
            chunks=chunks,
            stats=stats,
        )


def _file_counts(files: list[RepositoryFile]) -> dict[str, int]:
    result = {
        "indexed": 0,
        "excluded_secret": 0,
        "excluded_binary": 0,
        "excluded_size": 0,
        "skipped": 0,
    }
    for file in files:
        result[file.status] += 1
    return result
