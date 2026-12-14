"""Pure, unit-testable GUI state formatting and format-row builders."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from orion_downloader.constants import SUPPORTED_AUDIO_BITRATES, SUPPORTED_AUDIO_FORMATS
from orion_downloader.core.models import MediaFormat
from orion_downloader.downloader.progress import ProgressSnapshot


@dataclass(frozen=True)
class FormatRow:
    """Normalized selectable row shown in the GUI format table."""

    index: int
    quality_label: str
    quality_key: str
    container: str
    codec: str
    size_text: str
    is_video: bool = True
    audio_format: str = "mp3"
    audio_bitrate: str = "192k"


def format_file_size(num_bytes: int | None) -> str:
    """Format byte count into human-readable KB/MB/GB string."""
    if num_bytes is None or num_bytes <= 0:
        return "Est."
    units = ["B", "KB", "MB", "GB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            if unit in {"B", "KB", "MB"} and size >= 100:
                return f"{size:.0f} {unit}"
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


def format_duration_clock(seconds: int | None) -> str:
    """Format seconds into MM:SS or HH:MM:SS clock notation."""
    if seconds is None or seconds < 0:
        return "--:--"
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_views(count: int | None) -> str:
    """Format view count with comma separators."""
    if count is None or count < 0:
        return "N/A views"
    return f"{count:,} views"


def format_subscribers(count: int | None) -> str:
    """Format subscriber count compactly (e.g. 12.4M subscribers)."""
    if count is None or count < 0:
        return ""
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M subscribers"
    if count >= 1_000:
        return f"{count / 1_000:.1f}K subscribers"
    return f"{count} subscribers"


def format_upload_date(raw: str | None) -> str:
    """Format YYYYMMDD upload date into readable 'Mar 15, 2024' form."""
    if not raw:
        return "Unknown date"
    cleaned = raw.strip()
    if len(cleaned) == 8 and cleaned.isdigit():
        try:
            dt = datetime.strptime(cleaned, "%Y%m%d")
            return dt.strftime("%b %d, %Y")
        except ValueError:
            return cleaned
    return cleaned


def _friendly_codec(vcodec: str) -> str:
    lowered = vcodec.lower()
    if lowered.startswith(("avc1", "h264")):
        return "H.264"
    if lowered.startswith(("vp9", "vp09")):
        return "VP9"
    if lowered.startswith(("av01", "av1")):
        return "AV1"
    if lowered.startswith(("hev1", "hvc1", "hevc")):
        return "H.265"
    return vcodec if vcodec and vcodec != "none" else "Auto"


def _quality_badge(height: int) -> str:
    if height >= 2160:
        return f"{height}p (4K)"
    if height >= 1440:
        return f"{height}p (2K)"
    if height >= 720:
        return f"{height}p (HD)"
    return f"{height}p"


def build_video_format_rows(formats: list[MediaFormat]) -> list[FormatRow]:
    """Build deduplicated, highest-first video format rows for the GUI table."""
    video_formats = [f for f in formats if f.has_video and f.height is not None and f.height >= 144]
    if not video_formats:
        return [
            FormatRow(
                index=1,
                quality_label="Best Available",
                quality_key="best",
                container="MP4",
                codec="Auto",
                size_text="Est.",
                is_video=True,
            )
        ]

    # Pick the best representative per height, preferring mp4/h264 when tied
    best_by_height: dict[int, MediaFormat] = {}
    for fmt in video_formats:
        assert fmt.height is not None
        h = fmt.height
        existing = best_by_height.get(h)
        score = (
            1 if fmt.ext.lower() == "mp4" else 0,
            1 if "avc" in fmt.vcodec.lower() else 0,
            1 if fmt.has_audio else 0,
            fmt.filesize or 0,
            fmt.tbr or 0.0,
        )
        if existing is None:
            best_by_height[h] = fmt
        else:
            existing_score = (
                1 if existing.ext.lower() == "mp4" else 0,
                1 if "avc" in existing.vcodec.lower() else 0,
                1 if existing.has_audio else 0,
                existing.filesize or 0,
                existing.tbr or 0.0,
            )
            if score > existing_score:
                best_by_height[h] = fmt

    # Add approximate best audio size if selected stream is video-only
    audio_sizes = [
        f.filesize for f in formats if f.has_audio and not f.has_video and f.filesize
    ]
    best_audio_size = max(audio_sizes) if audio_sizes else 0

    rows: list[FormatRow] = []
    for idx, height in enumerate(sorted(best_by_height.keys(), reverse=True), start=1):
        fmt = best_by_height[height]
        est_size = fmt.filesize
        if est_size and not fmt.has_audio and best_audio_size:
            est_size += best_audio_size
        container = "MP4" if fmt.ext.lower() not in {"mp4", "webm"} else fmt.ext.upper()
        rows.append(
            FormatRow(
                index=idx,
                quality_label=_quality_badge(height),
                quality_key=f"{height}p",
                container=container,
                codec=_friendly_codec(fmt.vcodec),
                size_text=format_file_size(est_size),
                is_video=True,
            )
        )
    return rows


def build_audio_preset_rows() -> list[FormatRow]:
    """Build standard audio extraction preset rows for the Audio Only tab."""
    presets: list[tuple[str, str, str]] = [
        ("MP3 320 kbps (High)", "mp3", "320k"),
        ("MP3 192 kbps (Balanced)", "mp3", "192k"),
        ("MP3 128 kbps (Compact)", "mp3", "128k"),
        ("M4A 192 kbps (AAC)", "m4a", "192k"),
        ("WAV Lossless (PCM)", "wav", "320k"),
    ]
    rows: list[FormatRow] = []
    for idx, (label, fmt, br) in enumerate(presets, start=1):
        if fmt not in SUPPORTED_AUDIO_FORMATS or br not in SUPPORTED_AUDIO_BITRATES:
            continue
        codec = "LAME MP3" if fmt == "mp3" else ("AAC" if fmt == "m4a" else "PCM 16-bit")
        rows.append(
            FormatRow(
                index=idx,
                quality_label=label,
                quality_key=f"{fmt}/{br}",
                container=fmt.upper(),
                codec=codec,
                size_text="FFmpeg",
                is_video=False,
                audio_format=fmt,
                audio_bitrate=br,
            )
        )
    return rows


class GuiProgressReporter:
    """Thread-safe throttled ProgressReporter forwarding snapshots to the GUI."""

    def __init__(
        self,
        callback: Callable[[ProgressSnapshot], None],
        *,
        min_interval_sec: float = 0.08,
    ) -> None:
        self._callback = callback
        self._min_interval = min_interval_sec
        self._last_emit = 0.0

    def on_progress(self, snapshot: ProgressSnapshot) -> None:
        now = time.monotonic()
        if snapshot.status == "finished" or (now - self._last_emit) >= self._min_interval:
            self._last_emit = now
            self._callback(snapshot)

    def finish(self) -> None:
        return None
