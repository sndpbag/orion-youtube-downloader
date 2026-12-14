"""Unit tests for filename sanitization, path traversal protection, and SHA-256."""

from __future__ import annotations

from pathlib import Path

import pytest

from orion_downloader.core.exceptions import ValidationError
from orion_downloader.utils.files import (
    cleanup_temp_files,
    compute_sha256,
    safe_resolve_path,
    sanitize_filename,
)


def test_sanitize_filename_removes_illegal_and_reserved() -> None:
    assert sanitize_filename('My <Video>: "Test" / 2026?') == "My _Video__ _Test_ _ 2026_"
    assert sanitize_filename("CON") == "_CON"
    assert sanitize_filename("nul.txt") == "_nul.txt"
    assert sanitize_filename("   ...   ") == "orion_media"
    assert len(sanitize_filename("a" * 300)) <= 180


def test_safe_resolve_path_blocks_traversal(tmp_path: Path) -> None:
    safe = safe_resolve_path(tmp_path, "video.mp4")
    assert safe.parent == tmp_path.resolve()
    assert safe.name == "video.mp4"

    for bad in ("../evil.mp4", "..\\evil.mp4", "sub/evil.mp4", "sub\\evil.mp4", ""):
        with pytest.raises(ValidationError):
            safe_resolve_path(tmp_path, bad)


def test_compute_sha256_and_cleanup(tmp_path: Path) -> None:
    sample = tmp_path / "sample.bin"
    sample.write_bytes(b"orion-youtube-downloader")
    digest = compute_sha256(sample)
    assert len(digest) == 64

    cleanup_temp_files(sample, tmp_path / "nonexistent.tmp")
    assert not sample.exists()
