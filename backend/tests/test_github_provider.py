from __future__ import annotations

import base64

import httpx
import pytest

from app.providers.github import GitHubProvider, GitHubProviderError


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_github_provider_uses_fixed_api_and_reads_selected_repo_files() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.url.host == "api.github.com"
        assert request.headers["Authorization"] == "Bearer github_pat_fixture"
        if request.url.path == "/repos/octo-labs/practice/commits/main":
            return httpx.Response(
                200,
                json={
                    "sha": "commit-sha",
                    "commit": {"tree": {"sha": "tree-sha"}},
                },
            )
        if request.url.path == "/repos/octo-labs/practice/git/trees/tree-sha":
            return httpx.Response(
                200,
                json={
                    "tree": [
                        {
                            "type": "blob",
                            "path": "src/main.py",
                            "sha": "blob-sha",
                            "size": 7,
                        }
                    ]
                },
            )
        if request.url.path == "/repos/octo-labs/practice/contents/src/main.py":
            return httpx.Response(
                200,
                json={
                    "encoding": "base64",
                    "content": base64.b64encode(b"answer\n").decode("ascii"),
                },
            )
        raise AssertionError(f"Unexpected GitHub request: {request.url.path}")

    provider = GitHubProvider(httpx.MockTransport(handler))
    tree = await provider.get_default_tree(
        "github_pat_fixture",
        "octo-labs",
        "practice",
        "main",
    )
    content = await provider.get_file_content(
        "github_pat_fixture",
        "octo-labs",
        "practice",
        "src/main.py",
        tree.commit_sha,
    )

    assert tree.commit_sha == "commit-sha"
    assert tree.files[0].path == "src/main.py"
    assert content == b"answer\n"
    assert len(seen) == 3
    assert all(request.url.host == "api.github.com" for request in seen)


@pytest.mark.anyio
async def test_github_provider_sanitizes_permission_errors_and_rejects_bad_names() -> None:
    token = "github_pat_fixture"
    provider = GitHubProvider(
        httpx.MockTransport(
            lambda _request: httpx.Response(
                403,
                json={"message": f"token {token} cannot access this repo"},
            )
        )
    )

    with pytest.raises(GitHubProviderError) as error:
        await provider.validate_token(token)
    assert error.value.code == "github_access_denied"
    assert token not in str(error.value)

    with pytest.raises(GitHubProviderError, match="invalid"):
        await GitHubProvider().get_repository(token, "owner/../../evil.invalid", "repo")
