from __future__ import annotations

import ast
import hashlib
import re
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

MAX_FILE_BYTES = 256 * 1024
MAX_REPOSITORY_FILES = 250
MAX_REPOSITORY_BYTES = 5 * 1024 * 1024
MAX_CHUNK_CHARS = 12_000
MAX_CHUNK_LINES = 160
MAX_SEARCH_RESULTS = 10

FileStatus = Literal[
    "indexed",
    "excluded_secret",
    "excluded_binary",
    "excluded_size",
    "skipped",
]

_SUPPORTED_SUFFIXES = {
    ".c",
    ".cc",
    ".cpp",
    ".cs",
    ".css",
    ".go",
    ".h",
    ".hpp",
    ".html",
    ".java",
    ".js",
    ".jsx",
    ".json",
    ".kt",
    ".md",
    ".mdx",
    ".py",
    ".rs",
    ".sh",
    ".sql",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}
_BINARY_SUFFIXES = {
    ".7z",
    ".avif",
    ".bmp",
    ".class",
    ".dll",
    ".doc",
    ".docx",
    ".exe",
    ".gif",
    ".ico",
    ".jpeg",
    ".jpg",
    ".mp3",
    ".mp4",
    ".pdf",
    ".png",
    ".so",
    ".svgz",
    ".tar",
    ".webp",
    ".woff",
    ".woff2",
    ".zip",
}
_IGNORED_SEGMENTS = {
    ".git",
    ".next",
    "__pycache__",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "vendor",
    "venv",
}
_SECRET_PATH = re.compile(
    r"(?:^|/)(?:\.env(?:\..*)?|[^/]*(?:secret|credential|private[_-]?key)[^/]*"
    r"|id_(?:rsa|dsa|ed25519)|[^/]+\.pem)$",
    re.IGNORECASE,
)
_SECRET_CONTENT = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(
        r"(?i)\b(?:api[_-]?key|client[_-]?secret|password)\s*[:=]\s*"
        r"[\"']?[A-Za-z0-9_./+=-]{20,}"
    ),
)


class GitHubConnectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pat: SecretStr = Field(min_length=20, max_length=255)
    expires_at: datetime

    @field_validator("pat")
    @classmethod
    def require_fine_grained_pat(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value()
        if not token.startswith("github_pat_"):
            raise ValueError("Use a GitHub fine-grained personal access token.")
        if not re.fullmatch(r"github_pat_[A-Za-z0-9_]+", token):
            raise ValueError("The GitHub token format is invalid.")
        return value

    @field_validator("expires_at")
    @classmethod
    def require_bounded_timezone_expiry(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Provide the GitHub token expiry with a timezone.")
        now = datetime.now(UTC)
        if value <= now or value > now + timedelta(days=366):
            raise ValueError("The declared token expiry must be within the next 366 days.")
        return value.astimezone(UTC)


class GitHubSelectRepositoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner: str = Field(min_length=1, max_length=39)
    name: str = Field(min_length=1, max_length=100)


class GitHubIndexRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_external_processing: bool = False


class GitHubRepoSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    owner: str
    name: str
    default_branch: str | None
    private: bool


class RepositoryFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, max_length=1024)
    blob_sha: str | None = None
    size: int = Field(ge=0)
    language: str | None = None
    status: FileStatus


class IndexedChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    symbol: str | None
    start_line: int
    end_line: int
    content: str
    content_hash: str
    source_sha: str
    embedding: list[float] = Field(min_length=768, max_length=768)


class GitHubIndexStats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    files_seen: int = Field(ge=0)
    files_indexed: int = Field(ge=0)
    chunks_indexed: int = Field(ge=0)
    excluded_secret: int = Field(ge=0)
    excluded_binary: int = Field(ge=0)
    excluded_size: int = Field(ge=0)
    skipped: int = Field(ge=0)


class GitHubSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=3, max_length=500)
    repo_id: UUID | None = None
    confirm_external_processing: bool = False


class GitHubSearchResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    repo_id: str
    owner: str
    name: str
    path: str
    start_line: int
    end_line: int
    content: str
    score: float
    commit_sha: str | None


def _safe_path(path: str) -> str:
    normalized = path.replace("\\", "/").strip("/")
    if not normalized or any(part in {"", ".", ".."} for part in normalized.split("/")):
        raise ValueError("Repository path is invalid.")
    if len(normalized) > 1024:
        raise ValueError("Repository path is too long.")
    return normalized


def classify_file(path: str, size: int, content: bytes | None = None) -> FileStatus:
    normalized = _safe_path(path)
    parts = normalized.split("/")
    if any(part.lower() in _IGNORED_SEGMENTS for part in parts):
        return "skipped"
    if _SECRET_PATH.search(normalized):
        return "excluded_secret"
    if size > MAX_FILE_BYTES:
        return "excluded_size"
    suffix = "." + normalized.rsplit(".", 1)[-1].lower() if "." in normalized else ""
    if suffix in _BINARY_SUFFIXES:
        return "excluded_binary"
    if suffix not in _SUPPORTED_SUFFIXES:
        return "skipped"
    if content is None:
        return "indexed"
    if b"\x00" in content:
        return "excluded_binary"
    try:
        decoded = content.decode("utf-8")
    except UnicodeDecodeError:
        return "excluded_binary"
    if _contains_secret(decoded):
        return "excluded_secret"
    return "indexed"


def _contains_secret(content: str) -> bool:
    return any(pattern.search(content) for pattern in _SECRET_CONTENT)


def language_for_path(path: str) -> str | None:
    suffix = "." + path.rsplit(".", 1)[-1].lower() if "." in path else ""
    return {
        ".cs": "csharp",
        ".go": "go",
        ".java": "java",
        ".js": "javascript",
        ".jsx": "javascript",
        ".kt": "kotlin",
        ".md": "markdown",
        ".mdx": "markdown",
        ".py": "python",
        ".rs": "rust",
        ".sh": "shell",
        ".sql": "sql",
        ".ts": "typescript",
        ".tsx": "typescript",
    }.get(suffix)


def _line_chunks(path: str, source: str) -> list[tuple[str | None, int, int, str]]:
    lines = source.splitlines()
    chunks: list[tuple[str | None, int, int, str]] = []
    start = 0
    while start < len(lines):
        end = start
        char_count = 0
        while end < len(lines) and end - start < MAX_CHUNK_LINES:
            line_size = len(lines[end])
            if end > start and char_count + line_size > MAX_CHUNK_CHARS:
                break
            char_count += line_size
            end += 1
            if char_count >= MAX_CHUNK_CHARS:
                break
        if end == start:
            end += 1
        text = "\n".join(lines[start:end])
        while len(text) > MAX_CHUNK_CHARS:
            chunks.append(
                (None, start + 1, start + 1, text[:MAX_CHUNK_CHARS])
            )
            text = text[MAX_CHUNK_CHARS:]
        if text:
            chunks.append((None, start + 1, end, text))
        start = end
    return chunks


def _python_chunks(source: str) -> list[tuple[str | None, int, int, str]]:
    tree = ast.parse(source)
    lines = source.splitlines()
    nodes = tree.body
    if not nodes:
        return _line_chunks("<python>", source)
    chunks: list[tuple[str | None, int, int, str]] = []
    for node in nodes:
        start = node.lineno
        end = getattr(node, "end_lineno", start)
        name = getattr(node, "name", None)
        snippet = "\n".join(lines[start - 1 : end])
        if len(snippet) <= MAX_CHUNK_CHARS:
            chunks.append((name, start, end, snippet))
        else:
            for _, chunk_start, chunk_end, part in _line_chunks("", snippet):
                chunks.append(
                    (name, start + chunk_start - 1, start + chunk_end - 1, part)
                )
    return chunks


def split_source(path: str, source: str, source_sha: str) -> list[dict[str, object]]:
    normalized = _safe_path(path)
    if not source.strip():
        return []
    try:
        sections = (
            _python_chunks(source)
            if normalized.lower().endswith(".py")
            else _line_chunks(normalized, source)
        )
    except SyntaxError:
        sections = _line_chunks(normalized, source)
    return [
        {
            "path": normalized,
            "symbol": symbol,
            "start_line": start,
            "end_line": end,
            "content": content,
            "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            "source_sha": source_sha,
        }
        for symbol, start, end, content in sections
        if content.strip()
    ]
