"""High-level application coordinator tying extractor, downloader, history, and config together."""

from __future__ import annotations

from pathlib import Path

from orion_downloader.config import AppConfig, ConfigManager
from orion_downloader.core.models import (
    DoctorCheck,
    DownloadRequest,
    DownloadResult,
    HistoryRecord,
    PlaylistDownloadReport,
    PlaylistInfo,
    SubtitleTrack,
    UpdateCheckResult,
    VideoInfo,
)
from orion_downloader.database.db import DatabaseManager
from orion_downloader.database.history import HistoryRepository
from orion_downloader.downloader.engine import MediaDownloadEngine
from orion_downloader.downloader.progress import ProgressReporter
from orion_downloader.extractors.youtube.extractor import YouTubeExtractor
from orion_downloader.playlist.manager import PlaylistManager
from orion_downloader.subtitles.manager import SubtitleManager
from orion_downloader.utils.system import check_for_updates, run_doctor


class OrionManager:
    """Facade used by the CLI and interactive menu."""

    def __init__(
        self,
        *,
        config_manager: ConfigManager | None = None,
        db_manager: DatabaseManager | None = None,
        extractor: YouTubeExtractor | None = None,
        downloader: MediaDownloadEngine | None = None,
    ) -> None:
        self.config_manager = config_manager or ConfigManager()
        self.db_manager = db_manager or DatabaseManager()
        self.history = HistoryRepository(self.db_manager)
        self.config: AppConfig = self.config_manager.load()
        self.extractor = extractor or YouTubeExtractor()
        self.downloader = downloader or MediaDownloadEngine(
            self.config,
            extractor=self.extractor,
        )
        self.playlists = PlaylistManager(self.extractor, self.downloader, self.history)
        self.subtitles = SubtitleManager(self.extractor)

    def reload_config(self) -> AppConfig:
        """Reload configuration from disk."""
        self.config = self.config_manager.load()
        return self.config

    def get_video_info(self, url: str) -> VideoInfo:
        """Inspect video metadata and available formats."""
        return self.extractor.extract_video_info(url)

    def download_video(
        self,
        url: str,
        *,
        quality: str | None = None,
        container: str | None = None,
        output_dir: Path | None = None,
        filename: str | None = None,
        resume: bool = True,
        reporter: ProgressReporter | None = None,
    ) -> DownloadResult:
        """Download a video and persist result in SQLite history."""
        req = DownloadRequest(
            url=url,
            output_dir=output_dir or self.config.resolved_download_directory(),
            quality=quality or self.config.default_format,
            container=container or self.config.default_container,
            filename=filename,
            resume=resume,
        )
        try:
            result = self.downloader.download_video(req, reporter=reporter)
            self.history.add(
                HistoryRecord(
                    video_id=result.video_id,
                    title=result.title,
                    output_filename=str(result.output_path),
                    file_size=result.file_size,
                    status="completed",
                    selected_format=result.selected_format,
                    url=url,
                )
            )
            return result
        except Exception:
            self.history.add(
                HistoryRecord(
                    video_id="unknown",
                    title=filename or url,
                    output_filename="",
                    file_size=0,
                    status="failed",
                    selected_format=f"{req.quality}/{req.container}",
                    url=url,
                )
            )
            raise

    def download_audio(
        self,
        url: str,
        *,
        audio_format: str | None = None,
        bitrate: str | None = None,
        output_dir: Path | None = None,
        filename: str | None = None,
        resume: bool = True,
        reporter: ProgressReporter | None = None,
    ) -> DownloadResult:
        """Download and convert audio and persist result in SQLite history."""
        req = DownloadRequest(
            url=url,
            output_dir=output_dir or self.config.resolved_download_directory(),
            audio_only=True,
            audio_format=audio_format or self.config.audio_format,
            audio_bitrate=bitrate or self.config.audio_bitrate,
            filename=filename,
            resume=resume,
        )
        try:
            result = self.downloader.download_audio(req, reporter=reporter)
            self.history.add(
                HistoryRecord(
                    video_id=result.video_id,
                    title=result.title,
                    output_filename=str(result.output_path),
                    file_size=result.file_size,
                    status="completed",
                    selected_format=result.selected_format,
                    url=url,
                )
            )
            return result
        except Exception:
            self.history.add(
                HistoryRecord(
                    video_id="unknown",
                    title=filename or url,
                    output_filename="",
                    file_size=0,
                    status="failed",
                    selected_format=f"{req.audio_format}/{req.audio_bitrate}",
                    url=url,
                )
            )
            raise

    def download_thumbnail(
        self,
        url: str,
        *,
        output_dir: Path | None = None,
        filename: str | None = None,
        reporter: ProgressReporter | None = None,
    ) -> DownloadResult:
        """Download a video thumbnail."""
        target_dir = output_dir or self.config.resolved_download_directory()
        return self.downloader.download_thumbnail(
            url,
            target_dir,
            filename=filename,
            reporter=reporter,
        )

    def inspect_playlist(self, url: str) -> PlaylistInfo:
        """Inspect playlist metadata and entries."""
        return self.playlists.inspect_playlist(url)

    def download_playlist(
        self,
        url: str,
        *,
        items_spec: str | None = None,
        quality: str | None = None,
        container: str | None = None,
        output_dir: Path | None = None,
        skip_existing: bool = True,
        resume: bool = True,
        reporter: ProgressReporter | None = None,
    ) -> PlaylistDownloadReport:
        """Download a playlist batch."""
        return self.playlists.download_playlist(
            url,
            output_dir or self.config.resolved_download_directory(),
            items_spec=items_spec,
            quality=quality or self.config.default_format,
            container=container or self.config.default_container,
            skip_existing=skip_existing,
            resume=resume,
            reporter=reporter,
        )

    def list_subtitles(self, url: str) -> tuple[list[SubtitleTrack], list[SubtitleTrack]]:
        """List available manual and automatic subtitles."""
        return self.subtitles.list_subtitles(url)

    def download_subtitle(
        self,
        url: str,
        *,
        language: str = "en",
        fmt: str = "srt",
        include_auto: bool = True,
        output_dir: Path | None = None,
        reporter: ProgressReporter | None = None,
    ) -> Path:
        """Download a subtitle track."""
        return self.subtitles.download_subtitle(
            url,
            output_dir or self.config.resolved_download_directory(),
            language=language,
            fmt=fmt,
            include_auto=include_auto,
            reporter=reporter,
        )

    def doctor(self) -> list[DoctorCheck]:
        """Run system diagnostics."""
        return run_doctor(self.config_manager, self.db_manager.db_path)

    def update_check(self) -> list[UpdateCheckResult]:
        """Check PyPI for available updates."""
        return check_for_updates()
