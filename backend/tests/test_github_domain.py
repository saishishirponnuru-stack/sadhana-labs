from __future__ import annotations

from app.domain.github import classify_file, split_source


def test_secret_paths_and_content_are_excluded_without_returning_source() -> None:
    secret = b"token = github_pat_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

    assert classify_file(".env.production", 0) == "excluded_secret"
    assert classify_file("config/settings.py", len(secret), secret) == "excluded_secret"


def test_binary_large_unsupported_and_vendor_files_are_excluded() -> None:
    assert classify_file("assets/logo.png", 100, b"\x89PNG") == "excluded_binary"
    assert classify_file("src/module.py", 300_000) == "excluded_size"
    assert classify_file("src/module.py", 3, b"\x00\x01\x02") == "excluded_binary"
    assert classify_file("node_modules/pkg/index.js", 100) == "skipped"
    assert classify_file("assets/logo.bin", 100) == "skipped"


def test_python_chunks_keep_symbol_and_source_line_ranges() -> None:
    source = "import math\n\n\ndef area(radius):\n    return math.pi * radius ** 2\n"

    chunks = split_source("src/geometry.py", source, "commit-abc")

    assert [chunk["symbol"] for chunk in chunks] == [None, "area"]
    assert chunks[1]["path"] == "src/geometry.py"
    assert chunks[1]["start_line"] == 4
    assert chunks[1]["end_line"] == 5
    assert chunks[1]["source_sha"] == "commit-abc"


def test_invalid_python_falls_back_to_bounded_line_chunks() -> None:
    source = "def broken(:\n" + ("x" * 13_000) + "\n"

    chunks = split_source("src/broken.py", source, "sha")

    assert chunks
    assert all(len(str(chunk["content"])) <= 12_000 for chunk in chunks)
