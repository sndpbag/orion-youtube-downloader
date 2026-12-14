"""Pydantic v2 data models for Orion YouTube Downloader."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

DownloadStatus = Literal["completed", "failed", "cancelled", "skipped"]


class MediaFormat(BaseModel):
    """Represents a single verified media stream format."""

    format_id: str
    ext: str
    resolution: str = "unknown"
    height: int | None = None
    width: int | None = None
    fps: float | None = None
    vcodec: str = "none"
    acodec: str = "none"
    filesize: int | None = None
    tbr: float | None = None
    has_video: bool = False
    has_audio: bool = False


class SubtitleTrack(BaseModel):
    """Represents an available subtitle track."""

    language: str
    name: str = ""
    ext: str = "vtt"
    url: str = ""
    is_automatic: bool = False


class VideoInfo(BaseModel):
    """Normalized metadata for a single video."""

    video_id: str
    title: str
    channel: str = "Unknown"
    duration: int | None = None
    view_count: int | None = None
    upload_date: str | None = None
    channel_follower_count: int | None = None
    description: str = ""
    thumbnail_url: str | None = None
    webpage_url: str
    formats: list[MediaFormat] = Field(default_factory=list)
    subtitles: list[SubtitleTrack] = Field(default_factory=list)
    automatic_captions: list[SubtitleTrack] = Field(default_factory=list)


class PlaylistEntry(BaseModel):
    """Represents a single entry in a playlist."""

    index: int
    video_id: str
    title: str
    url: str
    duration: int | None = None
    channel: str = "Unknown"


class PlaylistInfo(BaseModel):
    """Normalized metadata for a playlist."""

    playlist_id: str
    title: str
    channel: str = "Unknown"
    webpage_url: str
    entries: list[PlaylistEntry] = Field(default_factory=list)


class DownloadRequest(BaseModel):
    """Parameters describing a video or audio download request."""

    url: str
    output_dir: Path
    quality: str = "best"
    container: str = "mp4"
    filename: str | None = None
    resume: bool = True
    audio_only: bool = False
    audio_format: str = "mp3"
    audio_bitrate: str = "192k"


class DownloadResult(BaseModel):
    """Outcome of a completed download operation."""

    video_id: str
    title: str
    output_path: Path
    file_size: int
    selected_format: str
    status: DownloadStatus = "completed"
    sha256: str | None = None


class PlaylistItemOutcome(BaseModel):
    """Outcome for a single item in a playlist batch download."""

    index: int
    video_id: str
    title: str
    status: DownloadStatus
    output_path: Path | None = None
    error: str | None = None


class PlaylistDownloadReport(BaseModel):
    """Summary report for a playlist batch download."""

    playlist_id: str
    playlist_title: str
    total_selected: int
    completed_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    outcomes: list[PlaylistItemOutcome] = Field(default_factory=list)


class HistoryRecord(BaseModel):
    """Represents a stored row in the SQLite download history."""

    id: int | None = None
    video_id: str
    title: str
    output_filename: str
    download_date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    file_size: int = 0
    status: DownloadStatus = "completed"
    selected_format: str = ""
    url: str = ""


class DoctorCheck(BaseModel):
    """Diagnostic check result for `orion-dl doctor`."""

    name: str
    ok: bool
    detail: str
    required: bool = True
    suggestion: str | None = None


class UpdateCheckResult(BaseModel):
    """Result of checking PyPI for package updates."""

    package_name: str
    current_version: str
    latest_version: str | None = None
    update_available: bool = False
    error: str | None = None
