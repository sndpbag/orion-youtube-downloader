"""HTTP Range resume metadata and byte-range validation helpers."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel

from orion_downloader.core.exceptions import ResumeError

_CONTENT_RANGE_RE = re.compile(r"^bytes\s+(\d+)-(\d+)/(\d+|\*)$", re.IGNORECASE)


class ResumeMetadata(BaseModel):
    """Sidecar metadata persisted next to a .part file to verify stream identity."""

    url: str
    etag: str | None = None
    last_modified: str | None = None
    total_size: int | None = None


def sidecar_path_for(part_path: Path) -> Path:
    """Return the sidecar metadata path corresponding to a .part file."""
    return Path(f"{part_path}.meta.json")


def load_resume_metadata(part_path: Path) -> ResumeMetadata | None:
    """Load sidecar metadata if present; return None if absent or unreadable."""
    meta_path = sidecar_path_for(part_path)
    if not meta_path.exists():
        return None
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        return ResumeMetadata.model_validate(data)
    except Exception:
        return None


def save_resume_metadata(part_path: Path, metadata: ResumeMetadata) -> None:
    """Persist sidecar resume metadata for a partial download."""
    meta_path = sidecar_path_for(part_path)
    meta_path.write_text(metadata.model_dump_json(indent=2), encoding="utf-8")


def build_range_headers(
    offset: int,
    metadata: ResumeMetadata | None = None,
) -> dict[str, str]:
    """Build HTTP Range and conditional validation headers for resuming from offset."""
    if offset <= 0:
        return {}
    headers: dict[str, str] = {"Range": f"bytes={offset}-"}
    if metadata and metadata.etag:
        headers["If-Range"] = metadata.etag
    elif metadata and metadata.last_modified:
        headers["If-Range"] = metadata.last_modified
    return headers


def validate_range_response(
    status_code: int,
    headers: Mapping[str, str],
    expected_offset: int,
    previous_metadata: ResumeMetadata | None = None,
) -> tuple[bool, int | None]:
    """Validate an HTTP response when resuming a partial file.

    Returns:
        (resumed_from_offset, total_size)
        - True if server honored HTTP 206 with a verified byte range starting at expected_offset.
        - False if server returned HTTP 200 (fresh download required).
    Raises:
        ResumeError: If range/validator headers show an incompatible or corrupted stream.
    """
    lowered = {k.lower(): v for k, v in headers.items()}
    if previous_metadata is not None:
        current_etag = lowered.get("etag")
        if previous_metadata.etag and current_etag and current_etag != previous_metadata.etag:
            raise ResumeError(
                "Remote stream ETag changed; refusing unsafe resume.",
                suggestion="Delete the partial file or re-run with --no-resume.",
            )
        current_lm = lowered.get("last-modified")
        if (
            previous_metadata.last_modified
            and current_lm
            and current_lm != previous_metadata.last_modified
        ):
            raise ResumeError(
                "Remote stream Last-Modified changed; refusing unsafe resume.",
                suggestion="Delete the partial file or re-run with --no-resume.",
            )

    if status_code == 200:
        cl = lowered.get("content-length")
        total = int(cl) if cl and cl.isdigit() else None
        return False, total

    if status_code != 206:
        raise ResumeError(
            f"Unexpected HTTP status {status_code} when attempting resume.",
            suggestion="Re-run the download with --no-resume.",
        )

    content_range = lowered.get("content-range")
    if not content_range:
        raise ResumeError("Server returned HTTP 206 without a Content-Range header.")

    match = _CONTENT_RANGE_RE.match(content_range.strip())
    if not match:
        raise ResumeError(f"Malformed Content-Range header: '{content_range}'.")

    start = int(match.group(1))
    end = int(match.group(2))
    total_group = match.group(3)
    total_size = int(total_group) if total_group.isdigit() else None

    if start != expected_offset:
        raise ResumeError(
            f"Range start mismatch: expected byte {expected_offset}, got {start}.",
            suggestion="Re-run with --no-resume to restart cleanly.",
        )
    if end < start:
        raise ResumeError(f"Invalid Content-Range bounds: {start}-{end}.")

    return True, total_size
