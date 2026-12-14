"""Protocol interfaces for decoupled components."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from orion_downloader.core.models import (
    DownloadRequest,
    DownloadResult,
    HistoryRecord,
    PlaylistInfo,
    VideoInfo,
)


class VideoExtractor(Protocol):
    """Extracts video and playlist metadata."""

    def extract_video_info(self, url: str) -> VideoInfo:
        """Fetch metadata and available formats for a video URL."""
        ...

    def extract_playlist_info(self, url: str) -> PlaylistInfo:
        """Fetch metadata and entries for a playlist URL."""
        ...


class MediaDownloader(Protocol):
    """Downloads media streams and auxiliary files."""

    def download_video(self, request: DownloadRequest) -> DownloadResult:
        """Download a video according to the request specification."""
        ...

    def download_audio(self, request: DownloadRequest) -> DownloadResult:
        """Download and convert audio according to the request specification."""
        ...


class AudioConverter(Protocol):
    """Converts audio streams to target formats."""

    def convert(
        self,
        input_path: Path,
        output_path: Path,
        audio_format: str,
        bitrate: str,
        metadata: dict[str, str] | None = None,
    ) -> Path:
        """Convert an audio/media file to the requested format and bitrate."""
        ...


class HistoryStore(Protocol):
    """Persists and queries download history records."""

    def add(self, record: HistoryRecord) -> int:
        """Insert a history record and return its primary key."""
        ...

    def list_recent(self, limit: int = 20) -> list[HistoryRecord]:
        """Return recent history records ordered newest first."""
        ...

    def has_completed(self, video_id: str) -> bool:
        """Return True if a completed download exists for video_id."""
        ...

    def clear(self) -> int:
        """Delete all history records and return count removed."""
        ...
