"""YouTube extractor adapter wrapping yt_dlp.YoutubeDL."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from orion_downloader.constants import DEFAULT_REQUEST_TIMEOUT_SECONDS
from orion_downloader.core.exceptions import ExtractionError, UnsupportedContentError
from orion_downloader.core.models import PlaylistInfo, VideoInfo
from orion_downloader.extractors.base import BaseExtractor
from orion_downloader.extractors.youtube.metadata import parse_playlist_info, parse_video_info
from orion_downloader.utils.validators import validate_playlist_url, validate_youtube_url

YdlFactory = Callable[[dict[str, Any]], Any]


def _default_ydl_factory(options: dict[str, Any]) -> Any:
    import yt_dlp

    return yt_dlp.YoutubeDL(options)


def _classify_yt_error(message: str) -> OrionErrorType:
    lowered = message.lower()
    if any(
        token in lowered
        for token in (
            "drm",
            "private video",
            "sign in",
            "members-only",
            "unavailable",
            "copyright",
            "age-restricted",
        )
    ):
        return UnsupportedContentError(
            f"Content cannot be accessed compliantly: {message}",
            suggestion="Only public, non-DRM, authorized YouTube videos are supported.",
        )
    return ExtractionError(
        f"Metadata extraction failed: {message}",
        suggestion="Check the URL, internet connection, or run 'orion-dl doctor'.",
    )


OrionErrorType = ExtractionError | UnsupportedContentError


class YouTubeExtractor(BaseExtractor):
    """Extracts video and playlist metadata via yt-dlp without bypassing protections."""

    def __init__(
        self,
        timeout: float = DEFAULT_REQUEST_TIMEOUT_SECONDS,
        ydl_factory: YdlFactory | None = None,
    ) -> None:
        self._timeout = timeout
        self._ydl_factory = ydl_factory or _default_ydl_factory

    def _base_options(self, *, extract_flat: bool = False) -> dict[str, Any]:
        return {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "socket_timeout": self._timeout,
            "noplaylist": not extract_flat,
            "extract_flat": "in_playlist" if extract_flat else False,
            "ignoreerrors": False,
        }

    def extract_video_info(self, url: str) -> VideoInfo:
        """Extract metadata and verified formats for a YouTube video."""
        cleaned_url = validate_youtube_url(url)
        options = self._base_options(extract_flat=False)
        try:
            with self._ydl_factory(options) as ydl:
                raw = ydl.extract_info(cleaned_url, download=False)
        except Exception as exc:
            raise _classify_yt_error(str(exc)) from exc

        if not isinstance(raw, dict):
            raise ExtractionError("Extractor returned an empty or invalid metadata payload.")

        return parse_video_info(raw, fallback_url=cleaned_url)

    def extract_playlist_info(self, url: str) -> PlaylistInfo:
        """Extract metadata and video entries for a YouTube playlist."""
        cleaned_url = validate_playlist_url(url)
        options = self._base_options(extract_flat=True)
        try:
            with self._ydl_factory(options) as ydl:
                raw = ydl.extract_info(cleaned_url, download=False)
        except Exception as exc:
            raise _classify_yt_error(str(exc)) from exc

        if not isinstance(raw, dict):
            raise ExtractionError("Extractor returned an empty playlist payload.")

        return parse_playlist_info(raw, fallback_url=cleaned_url)
