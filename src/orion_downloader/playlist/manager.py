"""Playlist inspection, selection, duplicate detection, and batch downloads."""

from __future__ import annotations

from pathlib import Path

from orion_downloader.core.models import (
    DownloadRequest,
    HistoryRecord,
    PlaylistDownloadReport,
    PlaylistEntry,
    PlaylistInfo,
    PlaylistItemOutcome,
)
from orion_downloader.database.history import HistoryRepository
from orion_downloader.downloader.engine import MediaDownloadEngine
from orion_downloader.downloader.progress import ProgressReporter
from orion_downloader.extractors.youtube.extractor import YouTubeExtractor
from orion_downloader.utils.validators import parse_playlist_items, validate_playlist_url


class PlaylistManager:
    """Handles playlist inspection and resilient batch downloading."""

    def __init__(
        self,
        extractor: YouTubeExtractor,
        downloader: MediaDownloadEngine,
        history: HistoryRepository,
    ) -> None:
        self._extractor = extractor
        self._downloader = downloader
        self._history = history

    def inspect_playlist(self, url: str) -> PlaylistInfo:
        """Fetch playlist metadata and entry list."""
        cleaned = validate_playlist_url(url)
        return self._extractor.extract_playlist_info(cleaned)

    def select_entries(
        self,
        playlist: PlaylistInfo,
        items_spec: str | None = None,
    ) -> list[PlaylistEntry]:
        """Filter playlist entries by 1-based selection spec (e.g. '1,3,5-7')."""
        if not items_spec:
            return list(playlist.entries)
        indices = set(parse_playlist_items(items_spec, max_items=len(playlist.entries)))
        return [entry for entry in playlist.entries if entry.index in indices]

    def download_playlist(
        self,
        url: str,
        output_dir: Path,
        *,
        items_spec: str | None = None,
        quality: str = "best",
        container: str = "mp4",
        skip_existing: bool = True,
        resume: bool = True,
        reporter: ProgressReporter | None = None,
    ) -> PlaylistDownloadReport:
        """Download selected items in a playlist, recording history and reporting failures."""
        playlist = self.inspect_playlist(url)
        selected = self.select_entries(playlist, items_spec=items_spec)

        report = PlaylistDownloadReport(
            playlist_id=playlist.playlist_id,
            playlist_title=playlist.title,
            total_selected=len(selected),
        )

        for entry in selected:
            if skip_existing and self._history.has_completed(entry.video_id):
                report.skipped_count += 1
                report.outcomes.append(
                    PlaylistItemOutcome(
                        index=entry.index,
                        video_id=entry.video_id,
                        title=entry.title,
                        status="skipped",
                    )
                )
                continue

            request = DownloadRequest(
                url=entry.url,
                output_dir=output_dir,
                quality=quality,
                container=container,
                resume=resume,
            )
            try:
                result = self._downloader.download_video(request, reporter=reporter)
                self._history.add(
                    HistoryRecord(
                        video_id=result.video_id,
                        title=result.title,
                        output_filename=str(result.output_path),
                        file_size=result.file_size,
                        status="completed",
                        selected_format=result.selected_format,
                        url=entry.url,
                    )
                )
                report.completed_count += 1
                report.outcomes.append(
                    PlaylistItemOutcome(
                        index=entry.index,
                        video_id=entry.video_id,
                        title=result.title,
                        status="completed",
                        output_path=result.output_path,
                    )
                )
            except Exception as exc:
                self._history.add(
                    HistoryRecord(
                        video_id=entry.video_id,
                        title=entry.title,
                        output_filename="",
                        file_size=0,
                        status="failed",
                        selected_format=f"{quality}/{container}",
                        url=entry.url,
                    )
                )
                report.failed_count += 1
                report.outcomes.append(
                    PlaylistItemOutcome(
                        index=entry.index,
                        video_id=entry.video_id,
                        title=entry.title,
                        status="failed",
                        error=str(exc),
                    )
                )

        return report
