from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

from app.domain.github import MAX_FILE_BYTES, MAX_REPOSITORY_FILES

GITHUB_API_BASE = "https://api.github.com"
MAX_JSON_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_REPOSITORY_PAGES = 5
_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


class GitHubProviderError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class GitHubRepository:
    repository_id: int
    owner: str
    name: str
    default_branch: str | None
    private: bool


@dataclass(frozen=True, slots=True)
class GitHubTreeFile:
    path: str
    blob_sha: str
    size: int


@dataclass(frozen=True, slots=True)
class GitHubTree:
    commit_sha: str
    files: list[GitHubTreeFile]


class GitHubProvider:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    async def validate_token(self, token: str) -> str:
        payload = await self._request_json(token, "GET", "/user")
        login = payload.get("login")
        if not isinstance(login, str) or not login:
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub did not return a valid account identity.",
            )
        return login

    async def list_repositories(self, token: str) -> list[GitHubRepository]:
        repositories: list[GitHubRepository] = []
        for page in range(1, MAX_REPOSITORY_PAGES + 1):
            payload = await self._request_json(
                token,
                "GET",
                "/user/repos",
                params={
                    "per_page": 100,
                    "page": page,
                    "sort": "updated",
                    "direction": "desc",
                    "affiliation": "owner,collaborator,organization_member",
                },
            )
            if not isinstance(payload, list):
                raise GitHubProviderError(
                    "github_invalid_response",
                    "GitHub returned an invalid repository list.",
                )
            repositories.extend(self._parse_repository(item) for item in payload)
            if len(payload) < 100:
                break
            if len(repositories) >= MAX_REPOSITORY_FILES:
                break
        return repositories[:MAX_REPOSITORY_FILES]

    async def get_repository(
        self,
        token: str,
        owner: str,
        name: str,
    ) -> GitHubRepository:
        _validate_repository_name(owner, name)
        payload = await self._request_json(
            token,
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(name, safe='')}",
        )
        return self._parse_repository(payload)

    async def get_default_tree(
        self,
        token: str,
        owner: str,
        name: str,
        default_branch: str,
    ) -> GitHubTree:
        _validate_repository_name(owner, name)
        if not default_branch or len(default_branch) > 255:
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub did not return a usable default branch.",
            )
        commit = await self._request_json(
            token,
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(name, safe='')}/commits/"
            f"{quote(default_branch, safe='')}",
        )
        commit_sha = self._nested_string(commit, "sha")
        tree_sha = self._nested_string(commit, "commit", "tree", "sha")
        tree = await self._request_json(
            token,
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(name, safe='')}/git/trees/"
            f"{quote(tree_sha, safe='')}",
            params={"recursive": "1"},
        )
        raw_entries = tree.get("tree")
        if not isinstance(raw_entries, list):
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub returned an invalid repository tree.",
            )
        files: list[GitHubTreeFile] = []
        for entry in raw_entries:
            if not isinstance(entry, dict) or entry.get("type") != "blob":
                continue
            path = entry.get("path")
            sha = entry.get("sha")
            size = entry.get("size")
            if (
                isinstance(path, str)
                and isinstance(sha, str)
                and isinstance(size, int)
                and size >= 0
            ):
                files.append(GitHubTreeFile(path=path, blob_sha=sha, size=size))
        return GitHubTree(commit_sha=commit_sha, files=files)

    async def get_file_content(
        self,
        token: str,
        owner: str,
        name: str,
        path: str,
        commit_sha: str,
    ) -> bytes:
        _validate_repository_name(owner, name)
        segments = "/".join(quote(segment, safe="") for segment in path.split("/"))
        payload = await self._request_json(
            token,
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(name, safe='')}/contents/{segments}",
            params={"ref": commit_sha},
            max_response_bytes=MAX_FILE_BYTES * 2 + 16 * 1024,
        )
        if payload.get("encoding") != "base64" or not isinstance(payload.get("content"), str):
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub did not return bounded base64 file content.",
            )
        encoded = "".join(payload["content"].split())
        try:
            content = base64.b64decode(encoded, validate=True)
        except ValueError as error:
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub returned invalid file content.",
            ) from error
        if len(content) > MAX_FILE_BYTES:
            raise GitHubProviderError(
                "github_file_too_large",
                "The repository file exceeds the indexing size limit.",
                413,
            )
        return content

    async def _request_json(
        self,
        token: str,
        method: str,
        path: str,
        *,
        params: dict[str, str | int] | None = None,
        max_response_bytes: int = MAX_JSON_RESPONSE_BYTES,
    ) -> Any:
        if not path.startswith("/") or path.startswith("//"):
            raise GitHubProviderError("github_invalid_path", "The GitHub API path is invalid.")
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Sadhana-Labs",
        }
        try:
            async with httpx.AsyncClient(
                base_url=GITHUB_API_BASE,
                headers=headers,
                timeout=httpx.Timeout(15.0, connect=3.0),
                follow_redirects=False,
                trust_env=False,
                transport=self._transport,
            ) as client:
                response = await client.request(method, path, params=params)
        except httpx.HTTPError as error:
            raise GitHubProviderError(
                "github_unavailable",
                "GitHub could not be reached. Retry the request later.",
            ) from error
        if len(response.content) > max_response_bytes:
            raise GitHubProviderError(
                "github_response_too_large",
                "GitHub returned a response over the configured size limit.",
                413,
            )
        if response.status_code in {401, 403}:
            code = (
                "github_rate_limited"
                if response.headers.get("X-RateLimit-Remaining") == "0"
                else "github_access_denied"
            )
            raise GitHubProviderError(
                code,
                "GitHub denied this request. Check the token's "
                "selected-repository read permissions.",
                403,
            )
        if response.status_code == 404:
            raise GitHubProviderError(
                "github_resource_not_found",
                "The selected GitHub resource is unavailable to this token.",
                404,
            )
        if response.status_code >= 400:
            raise GitHubProviderError(
                "github_request_failed",
                "GitHub could not complete this request.",
            )
        try:
            value = response.json()
        except ValueError as error:
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub returned malformed JSON.",
            ) from error
        if not isinstance(value, (dict, list)):
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub returned an unexpected response.",
            )
        return value

    @staticmethod
    def _parse_repository(value: Any) -> GitHubRepository:
        if not isinstance(value, dict):
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub returned an invalid repository record.",
            )
        owner_value = value.get("owner")
        owner = owner_value.get("login") if isinstance(owner_value, dict) else None
        repository_id = value.get("id")
        name = value.get("name")
        branch = value.get("default_branch")
        if (
            not isinstance(owner, str)
            or not isinstance(name, str)
            or not isinstance(repository_id, int)
        ):
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub returned an incomplete repository record.",
            )
        _validate_repository_name(owner, name)
        return GitHubRepository(
            repository_id=repository_id,
            owner=owner,
            name=name,
            default_branch=branch if isinstance(branch, str) else None,
            private=value.get("private") is True,
        )

    @staticmethod
    def _nested_string(value: Any, *path: str) -> str:
        current = value
        for part in path:
            if not isinstance(current, dict):
                break
            current = current.get(part)
        if not isinstance(current, str) or not current:
            raise GitHubProviderError(
                "github_invalid_response",
                "GitHub returned a commit without the required object identifier.",
            )
        return current


def _validate_repository_name(owner: str, name: str) -> None:
    if not _OWNER_RE.fullmatch(owner) or not _REPO_RE.fullmatch(name) or name in {".", ".."}:
        raise GitHubProviderError(
            "github_invalid_repository",
            "The selected repository name is invalid.",
            422,
        )
