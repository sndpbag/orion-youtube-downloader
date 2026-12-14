"""URL, domain, format, and option validators."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from orion_downloader.constants import (
    ALLOWED_YOUTUBE_HOSTS,
    SUPPORTED_AUDIO_BITRATES,
    SUPPORTED_AUDIO_FORMATS,
    SUPPORTED_QUALITIES,
    SUPPORTED_SUBTITLE_FORMATS,
    SUPPORTED_VIDEO_CONTAINERS,
)
from orion_downloader.core.exceptions import ValidationError

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_PLAYLIST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,}$")
_QUALITY_HEIGHT_RE = re.compile(r"^(\d{3,4})p$", re.IGNORECASE)


def validate_youtube_url(url: str) -> str:
    """Validate that a URL is an HTTPS/HTTP YouTube URL and return the cleaned URL."""
    cleaned = url.strip()
    if not cleaned:
        raise ValidationError(
            "URL cannot be empty.",
            suggestion="Provide a valid YouTube video or playlist URL.",
        )

    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise ValidationError(
            f"Unsupported URL scheme '{parsed.scheme or 'none'}'. Only http and https are allowed.",
            suggestion="Ensure the URL starts with https://",
        )

    hostname = (parsed.hostname or "").lower()
    if hostname not in ALLOWED_YOUTUBE_HOSTS:
        raise ValidationError(
            f"Unsupported domain '{hostname or 'unknown'}'. "
            "Only official YouTube domains are allowed.",
            suggestion="Use a youtube.com or youtu.be URL.",
        )

    return cleaned


def extract_video_id(url: str) -> str:
    """Extract and validate the 11-character YouTube video ID from a URL."""
    cleaned = validate_youtube_url(url)
    parsed = urlparse(cleaned)
    hostname = (parsed.hostname or "").lower()
    path_parts = [part for part in parsed.path.split("/") if part]

    candidate: str | None = None
    if hostname in {"youtu.be", "www.youtu.be"}:
        if path_parts:
            candidate = path_parts[0]
    elif parsed.path == "/watch":
        query_v = parse_qs(parsed.query).get("v", [])
        if query_v:
            candidate = query_v[0]
    elif len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live", "v"}:
        candidate = path_parts[1]

    if not candidate or not _VIDEO_ID_RE.match(candidate):
        raise ValidationError(
            f"Could not extract a valid YouTube video ID from '{cleaned}'.",
            suggestion="Provide a standard watch, shorts, or youtu.be video link.",
        )
    return candidate


def validate_playlist_url(url: str) -> str:
    """Validate that a YouTube URL references a playlist."""
    cleaned = validate_youtube_url(url)
    extract_playlist_id(cleaned)
    return cleaned


def extract_playlist_id(url: str) -> str:
    """Extract and validate a YouTube playlist ID from a URL."""
    cleaned = validate_youtube_url(url)
    parsed = urlparse(cleaned)
    list_params = parse_qs(parsed.query).get("list", [])
    if not list_params or not _PLAYLIST_ID_RE.match(list_params[0]):
        raise ValidationError(
            f"URL '{cleaned}' does not contain a valid playlist 'list' parameter.",
            suggestion="Use a YouTube playlist URL containing ?list=...",
        )
    return list_params[0]


def validate_quality(quality: str) -> str:
    """Validate and normalize a requested video quality string."""
    normalized = quality.strip().lower()
    if normalized in SUPPORTED_QUALITIES:
        return normalized
    match = _QUALITY_HEIGHT_RE.match(normalized)
    if match and 144 <= int(match.group(1)) <= 4320:
        return normalized
    allowed = ", ".join(SUPPORTED_QUALITIES)
    raise ValidationError(
        f"Unsupported quality '{quality}'.",
        suggestion=f"Use one of: {allowed}",
    )


def validate_container(container: str) -> str:
    """Validate and normalize a requested video container format."""
    normalized = container.strip().lower()
    if normalized not in SUPPORTED_VIDEO_CONTAINERS:
        allowed = ", ".join(SUPPORTED_VIDEO_CONTAINERS)
        raise ValidationError(
            f"Unsupported video container '{container}'.",
            suggestion=f"Supported containers: {allowed}",
        )
    return normalized


def validate_audio_format(audio_format: str) -> str:
    """Validate and normalize a requested audio output format."""
    normalized = audio_format.strip().lower()
    if normalized not in SUPPORTED_AUDIO_FORMATS:
        allowed = ", ".join(SUPPORTED_AUDIO_FORMATS)
        raise ValidationError(
            f"Unsupported audio format '{audio_format}'.",
            suggestion=f"Supported audio formats: {allowed}",
        )
    return normalized


def validate_bitrate(bitrate: str) -> str:
    """Validate and normalize a requested audio bitrate."""
    normalized = bitrate.strip().lower()
    if normalized not in SUPPORTED_AUDIO_BITRATES:
        allowed = ", ".join(SUPPORTED_AUDIO_BITRATES)
        raise ValidationError(
            f"Unsupported audio bitrate '{bitrate}'.",
            suggestion=f"Supported bitrates: {allowed}",
        )
    return normalized


def validate_subtitle_format(fmt: str) -> str:
    """Validate and normalize a requested subtitle output format."""
    normalized = fmt.strip().lower()
    if normalized not in SUPPORTED_SUBTITLE_FORMATS:
        allowed = ", ".join(SUPPORTED_SUBTITLE_FORMATS)
        raise ValidationError(
            f"Unsupported subtitle format '{fmt}'.",
            suggestion=f"Supported subtitle formats: {allowed}",
        )
    return normalized


def parse_playlist_items(spec: str, max_items: int | None = None) -> list[int]:
    """Parse a 1-based playlist selection string like '1,3,5-7' into sorted unique indices."""
    cleaned = spec.strip()
    if not cleaned:
        raise ValidationError("Playlist item selection cannot be empty.")

    selected: set[int] = set()
    for token in cleaned.split(","):
        part = token.strip()
        if not part:
            raise ValidationError(f"Invalid empty token in playlist items '{spec}'.")
        if "-" in part:
            bounds = part.split("-")
            if len(bounds) != 2 or not bounds[0].isdigit() or not bounds[1].isdigit():
                raise ValidationError(f"Invalid range '{part}' in playlist items '{spec}'.")
            start, end = int(bounds[0]), int(bounds[1])
            if start < 1 or end < start:
                raise ValidationError(
                    f"Invalid range '{part}': start must be >= 1 and <= end."
                )
            if max_items is not None and end > max_items:
                raise ValidationError(
                    f"Requested item {end} exceeds playlist length ({max_items})."
                )
            selected.update(range(start, end + 1))
        else:
            if not part.isdigit():
                raise ValidationError(f"Invalid index '{part}' in playlist items '{spec}'.")
            idx = int(part)
            if idx < 1:
                raise ValidationError("Playlist item indices start at 1.")
            if max_items is not None and idx > max_items:
                raise ValidationError(
                    f"Requested item {idx} exceeds playlist length ({max_items})."
                )
            selected.add(idx)

    return sorted(selected)
