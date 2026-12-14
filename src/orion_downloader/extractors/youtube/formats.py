"""Format filtering, ranking, and yt-dlp format selector construction."""

from __future__ import annotations

from orion_downloader.core.models import MediaFormat
from orion_downloader.utils.validators import validate_container, validate_quality


def _parse_height(quality: str) -> int | None:
    if quality in {"best", "worst"}:
        return None
    if quality.endswith("p") and quality[:-1].isdigit():
        return int(quality[:-1])
    return None


def build_ytdlp_format_selector(quality: str = "best", container: str = "mp4") -> str:
    """Build a verified yt-dlp format selector string honoring quality and container."""
    norm_quality = validate_quality(quality)
    norm_container = validate_container(container)

    if norm_quality == "worst":
        return f"worstvideo[ext={norm_container}]+worstaudio/worst[ext={norm_container}]/worst"

    max_height = _parse_height(norm_quality)
    if max_height is None:
        if norm_container == "mp4":
            return (
                "bestvideo[ext=mp4]+bestaudio[ext=m4a]/"
                "bestvideo+bestaudio/best[ext=mp4]/best"
            )
        return (
            "bestvideo[ext=webm]+bestaudio[ext=webm]/"
            "bestvideo+bestaudio/best[ext=webm]/best"
        )

    if norm_container == "mp4":
        return (
            f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/"
            f"bestvideo[height<={max_height}]+bestaudio/"
            f"best[height<={max_height}][ext=mp4]/best[height<={max_height}]"
        )
    return (
        f"bestvideo[height<={max_height}][ext=webm]+bestaudio[ext=webm]/"
        f"bestvideo[height<={max_height}]+bestaudio/"
        f"best[height<={max_height}][ext=webm]/best[height<={max_height}]"
    )


def filter_formats(
    formats: list[MediaFormat],
    quality: str = "best",
    container: str | None = None,
) -> list[MediaFormat]:
    """Filter MediaFormat entries by quality ceiling and optional container."""
    norm_quality = validate_quality(quality)
    norm_container = validate_container(container) if container else None
    max_height = _parse_height(norm_quality)

    result: list[MediaFormat] = []
    for fmt in formats:
        if norm_container and fmt.ext.lower() != norm_container:
            continue
        if (
            max_height is not None
            and fmt.has_video
            and (fmt.height is None or fmt.height > max_height)
        ):
            continue
        result.append(fmt)
    return result


def select_best_format(
    formats: list[MediaFormat],
    quality: str = "best",
    container: str | None = None,
) -> MediaFormat | None:
    """Select the highest-ranked available MediaFormat matching criteria."""
    norm_quality = validate_quality(quality)
    candidates = filter_formats(formats, quality=norm_quality, container=container)
    video_candidates = [f for f in candidates if f.has_video]
    pool = video_candidates or candidates
    if not pool:
        return None

    reverse = norm_quality != "worst"
    return sorted(
        pool,
        key=lambda f: (
            f.height or 0,
            1 if (f.has_video and f.has_audio) else 0,
            f.fps or 0.0,
            f.tbr or 0.0,
        ),
        reverse=reverse,
    )[0]


def summarize_resolutions(formats: list[MediaFormat]) -> list[str]:
    """Return sorted unique video resolutions present in formats."""
    heights = sorted(
        {f.height for f in formats if f.has_video and f.height is not None},
        reverse=True,
    )
    return [f"{h}p" for h in heights]
