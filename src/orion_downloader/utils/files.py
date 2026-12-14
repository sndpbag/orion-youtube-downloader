"""Safe filesystem, path traversal, hashing, and cleanup utilities."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from orion_downloader.constants import (
    DEFAULT_CHUNK_SIZE_BYTES,
    MAX_FILENAME_LENGTH,
    WINDOWS_RESERVED_NAMES,
)
from orion_downloader.core.exceptions import ValidationError

_ILLEGAL_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_RE = re.compile(r"\s+")


def sanitize_filename(name: str, fallback: str = "orion_media") -> str:
    """Sanitize a filename safely across Windows, macOS, and Linux."""
    cleaned = _ILLEGAL_CHARS_RE.sub("_", name)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip(" .")

    if not cleaned:
        cleaned = fallback

    stem_upper = cleaned.split(".")[0].upper()
    if stem_upper in WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}"

    if len(cleaned) > MAX_FILENAME_LENGTH:
        cleaned = cleaned[:MAX_FILENAME_LENGTH].rstrip(" .")

    return cleaned or fallback


def ensure_directory(path: Path) -> Path:
    """Ensure a directory exists and return its resolved Path."""
    resolved = path.expanduser().resolve()
    try:
        resolved.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValidationError(f"Cannot create directory '{resolved}': {exc}") from exc
    return resolved


def safe_resolve_path(base_dir: Path, filename: str) -> Path:
    """Resolve a target file path within base_dir, preventing path traversal."""
    base = ensure_directory(base_dir)
    if not filename or "/" in filename or "\\" in filename or ".." in Path(filename).parts:
        raise ValidationError(
            f"Unsafe filename '{filename}': path separators and '..' are not allowed.",
            suggestion="Pass a plain filename without directory components.",
        )

    candidate = (base / filename).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise ValidationError(
            f"Path traversal blocked for '{filename}'.",
        ) from exc
    return candidate


def compute_sha256(file_path: Path, chunk_size: int = DEFAULT_CHUNK_SIZE_BYTES) -> str:
    """Compute the lowercase hexadecimal SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def cleanup_temp_files(*paths: Path) -> None:
    """Remove temporary files if they exist, ignoring missing-file errors."""
    for path in paths:
        try:
            if path.exists() and path.is_file():
                path.unlink()
        except OSError:
            pass
