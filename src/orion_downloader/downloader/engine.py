"""Core media download engine orchestrating yt-dlp and AsyncHttpDownloader."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from orion_downloader.config import AppConfig
from orion_downloader.constants import DEFAULT_REQUEST_TIMEOUT_SECONDS
from orion_downloader.core.exceptions import DownloadError, UnsupportedContentError
from orion_downloader.core.models import DownloadRequest, DownloadResult, VideoInfo
from orion_downloader.downloader.http_engine import AsyncHttpDownloader
from orion_downloader.downloader.progress import (
    NullProgressReporter,
    ProgressReporter,
    make_ytdlp_progress_hook,
)
from orion_downloader.downloader.retry import RetryPolicy
from orion_downloader.extractors.youtube.extractor import YouTubeExtractor
from orion_downloader.extractors.youtube.formats import build_ytdlp_format_selector
from orion_downloader.utils.files import compute_sha256, safe_resolve_path, sanitize_filename
from orion_downloader.utils.validators import (
    validate_audio_format,
    validate_bitrate,
    validate_container,
    validate_quality,
    validate_youtube_url,
)

YdlFactory = Callable[[dict[str, Any]], Any]


def _default_ydl_factory(options: dict[str, Any]) -> Any:
    import yt_dlp

    return yt_dlp.YoutubeDL(options)


class MediaDownloadEngine:
    """Downloads videos, extracts audio, and fetches thumbnails safely."""

    def __init__(
        self,
        config: AppConfig,
        *,
        extractor: YouTubeExtractor | None = None,
        http_downloader: AsyncHttpDownloader | None = None,
        ydl_factory: YdlFactory | None = None,
    ) -> None:
        self._config = config
        self._extractor = extractor or YouTubeExtractor()
        self._http_downloader = http_downloader or AsyncHttpDownloader(
            retry_policy=RetryPolicy(max_retries=config.max_retries)
        )
        self._ydl_factory = ydl_factory or _default_ydl_factory

    def _resolve_target_stem(self, info: VideoInfo, custom_filename: str | None) -> str:
        raw_name = custom_filename if custom_filename else info.title
        return sanitize_filename(raw_name, fallback=info.video_id or "orion_video")

    def download_video(
        self,
        request: DownloadRequest,
        *,
        reporter: ProgressReporter | None = None,
    ) -> DownloadResult:
        """Download a YouTube video according to request parameters."""
        cleaned_url = validate_youtube_url(request.url)
        quality = validate_quality(request.quality)
        container = validate_container(request.container)

        info = self._extractor.extract_video_info(cleaned_url)
        stem = self._resolve_target_stem(info, request.filename)
        expected_filename = f"{stem}.{container}"
        target_path = safe_resolve_path(request.output_dir, expected_filename)
        outtmpl = str(target_path.with_suffix(".%(ext)s"))

        format_selector = build_ytdlp_format_selector(quality=quality, container=container)
        active_reporter = reporter or NullProgressReporter()

        ydl_opts: dict[str, Any] = {
            "format": format_selector,
            "merge_output_format": container,
            "outtmpl": outtmpl,
            "continuedl": request.resume,
            "nopart": False,
            "retries": self._config.max_retries,
            "fragment_retries": self._config.max_retries,
            "socket_timeout": DEFAULT_REQUEST_TIMEOUT_SECONDS,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "progress_hooks": [make_ytdlp_progress_hook(active_reporter)],
        }

        try:
            with self._ydl_factory(ydl_opts) as ydl:
                ydl.download([cleaned_url])
        except UnsupportedContentError:
            raise
        except Exception as exc:
            raise DownloadError(
                f"Video download failed: {exc}",
                suggestion=(
                    "Check FFmpeg availability and network connectivity, "
                    "or try --quality 720p."
                ),
            ) from exc
        finally:
            active_reporter.finish()

        final_path = self._locate_downloaded_file(target_path, stem, container)
        if not final_path.exists() or final_path.stat().st_size == 0:
            raise DownloadError("Download finished but output file is missing or empty.")

        return DownloadResult(
            video_id=info.video_id,
            title=info.title,
            output_path=final_path,
            file_size=final_path.stat().st_size,
            selected_format=f"{quality}/{container}",
            status="completed",
            sha256=compute_sha256(final_path),
        )

    def download_audio(
        self,
        request: DownloadRequest,
        *,
        reporter: ProgressReporter | None = None,
    ) -> DownloadResult:
        """Download and convert YouTube audio to mp3, m4a, or wav using FFmpeg."""
        cleaned_url = validate_youtube_url(request.url)
        audio_format = validate_audio_format(request.audio_format)
        bitrate = validate_bitrate(request.audio_bitrate)

        info = self._extractor.extract_video_info(cleaned_url)
        stem = self._resolve_target_stem(info, request.filename)
        expected_filename = f"{stem}.{audio_format}"
        target_path = safe_resolve_path(request.output_dir, expected_filename)
        outtmpl = str(target_path.with_suffix(".%(ext)s"))
        active_reporter = reporter or NullProgressReporter()

        ydl_opts: dict[str, Any] = {
            "format": "bestaudio/best",
            "outtmpl": outtmpl,
            "continuedl": request.resume,
            "nopart": False,
            "retries": self._config.max_retries,
            "socket_timeout": DEFAULT_REQUEST_TIMEOUT_SECONDS,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "progress_hooks": [make_ytdlp_progress_hook(active_reporter)],
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": audio_format,
                    "preferredquality": bitrate.rstrip("k"),
                },
                {"key": "FFmpegMetadata"},
            ],
        }

        try:
            with self._ydl_factory(ydl_opts) as ydl:
                ydl.download([cleaned_url])
        except UnsupportedContentError:
            raise
        except Exception as exc:
            raise DownloadError(
                f"Audio extraction failed: {exc}",
                suggestion="Ensure FFmpeg is installed and run 'orion-dl doctor'.",
            ) from exc
        finally:
            active_reporter.finish()

        final_path = self._locate_downloaded_file(target_path, stem, audio_format)
        if not final_path.exists() or final_path.stat().st_size == 0:
            raise DownloadError("Audio extraction finished but output file is missing or empty.")

        return DownloadResult(
            video_id=info.video_id,
            title=info.title,
            output_path=final_path,
            file_size=final_path.stat().st_size,
            selected_format=f"{audio_format}/{bitrate}",
            status="completed",
            sha256=compute_sha256(final_path),
        )

    def download_thumbnail(
        self,
        url: str,
        output_dir: Path,
        *,
        filename: str | None = None,
        reporter: ProgressReporter | None = None,
    ) -> DownloadResult:
        """Download the video's thumbnail using AsyncHttpDownloader."""
        cleaned_url = validate_youtube_url(url)
        info = self._extractor.extract_video_info(cleaned_url)
        if not info.thumbnail_url:
            raise DownloadError("No thumbnail URL is available for this video.")

        parsed_ext = Path(urlparse(info.thumbnail_url).path).suffix.lower()
        ext = parsed_ext if parsed_ext in {".jpg", ".jpeg", ".png", ".webp"} else ".jpg"
        stem = self._resolve_target_stem(info, filename)
        target_path = safe_resolve_path(output_dir, f"{stem}{ext}")

        saved_path = asyncio.run(
            self._http_downloader.download_file(
                info.thumbnail_url,
                target_path,
                resume=False,
                reporter=reporter,
            )
        )
        return DownloadResult(
            video_id=info.video_id,
            title=info.title,
            output_path=saved_path,
            file_size=saved_path.stat().st_size,
            selected_format=f"thumbnail/{ext.lstrip('.')}",
            status="completed",
            sha256=compute_sha256(saved_path),
        )

    @staticmethod
    def _locate_downloaded_file(expected: Path, stem: str, ext: str) -> Path:
        if expected.exists():
            return expected
        parent = expected.parent
        for candidate in parent.glob(f"{stem}.*"):
            if candidate.suffix.lower() == f".{ext}" and not candidate.name.endswith(".part"):
                return candidate
        for candidate in parent.glob(f"{stem}.*"):
            if not candidate.name.endswith((".part", ".meta.json")):
                return candidate
        return expected
