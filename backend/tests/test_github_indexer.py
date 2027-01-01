from __future__ import annotations

import pytest

from app.domain.github import MAX_REPOSITORY_FILES
from app.providers.github import GitHubTree, GitHubTreeFile
from app.services.github_indexer import GitHubIndexer


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class FixtureGitHub:
    def __init__(
        self,
        files: list[GitHubTreeFile],
        contents: dict[str, bytes],
    ) -> None:
        self.files = files
        self.contents = contents
        self.read_paths: list[str] = []

    async def get_default_tree(
        self,
        token: str,
        owner: str,
        name: str,
        default_branch: str,
    ) -> GitHubTree:
        assert token == "fixture-token"
        assert owner == "fixture-owner"
        assert name == "fixture-repo"
        assert default_branch == "main"
        return GitHubTree(commit_sha="commit-fixture", files=self.files)

    async def get_file_content(
        self,
        token: str,
        owner: str,
        name: str,
        path: str,
        commit_sha: str,
    ) -> bytes:
        self.read_paths.append(path)
        return self.contents[path]


class FixtureEmbeddings:
    def __init__(self) -> None:
        self.inputs: list[str] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.inputs.extend(texts)
        return [[0.0] * 768 for _ in texts]


@pytest.mark.anyio
async def test_indexer_quarantines_secret_content_before_chunking_or_embedding() -> None:
    readme = b"# Fixture project\n\nOnly test data.\n"
    secret_config = b"api_key = github_pat_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789\n"
    git = FixtureGitHub(
        files=[
            GitHubTreeFile("README.md", "blob-readme", len(readme)),
            GitHubTreeFile("config.py", "blob-secret", len(secret_config)),
            GitHubTreeFile(".env", "blob-env", 40),
            GitHubTreeFile("logo.png", "blob-image", 100),
            GitHubTreeFile("large.py", "blob-large", 300_000),
            GitHubTreeFile("vendor/pkg.py", "blob-vendor", 60),
        ],
        contents={
            "README.md": readme,
            "config.py": secret_config,
        },
    )
    embeddings = FixtureEmbeddings()
    indexer = GitHubIndexer(git, embeddings)

    plan = await indexer.prepare(
        repo={
            "owner": "fixture-owner",
            "name": "fixture-repo",
            "default_branch": "main",
        },
        previous={},
        token="fixture-token",
    )

    file_status = {file.path: file.status for file in plan.files}
    assert file_status["config.py"] == "excluded_secret"
    assert file_status[".env"] == "excluded_secret"
    assert file_status["logo.png"] == "excluded_binary"
    assert file_status["large.py"] == "excluded_size"
    assert file_status["vendor/pkg.py"] == "skipped"
    assert git.read_paths == ["README.md", "config.py"]
    assert all("github_pat_" not in content for content in embeddings.inputs)
    assert plan.stats.excluded_secret == 2
    assert plan.stats.chunks_indexed == len(plan.chunks)


@pytest.mark.anyio
async def test_indexer_reuses_unchanged_blob_without_fetch_or_reembedding() -> None:
    git = FixtureGitHub(
        files=[GitHubTreeFile("src/main.py", "same-blob", 20)],
        contents={},
    )
    embeddings = FixtureEmbeddings()
    indexer = GitHubIndexer(git, embeddings)

    plan = await indexer.prepare(
        repo={
            "owner": "fixture-owner",
            "name": "fixture-repo",
            "default_branch": "main",
        },
        previous={
            "src/main.py": {
                "blob_sha": "same-blob",
                "status": "indexed",
            }
        },
        token="fixture-token",
    )

    assert plan.unchanged_paths == {"src/main.py"}
    assert not git.read_paths
    assert not embeddings.inputs
    assert plan.stats.files_indexed == 1
    assert plan.stats.chunks_indexed == 0


@pytest.mark.anyio
async def test_indexer_limits_tree_processing_to_configured_file_cap() -> None:
    files = [
        GitHubTreeFile(f"docs/{index}.dat", f"sha-{index}", 1)
        for index in range(MAX_REPOSITORY_FILES + 1)
    ]
    git = FixtureGitHub(files, {})
    embeddings = FixtureEmbeddings()
    plan = await GitHubIndexer(git, embeddings).prepare(
        repo={
            "owner": "fixture-owner",
            "name": "fixture-repo",
            "default_branch": "main",
        },
        previous={},
        token="fixture-token",
    )

    assert plan.stats.files_seen == MAX_REPOSITORY_FILES + 1
    assert len(plan.files) == MAX_REPOSITORY_FILES
    assert plan.stats.skipped == MAX_REPOSITORY_FILES + 1
