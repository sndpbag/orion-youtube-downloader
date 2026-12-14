"""Abstract base class for media extractors."""

from __future__ import annotations

from abc import ABC, abstractmethod

from orion_downloader.core.models import PlaylistInfo, VideoInfo


class BaseExtractor(ABC):
    """Base interface for all media source extractors."""

    @abstractmethod
    def extract_video_info(self, url: str) -> VideoInfo:
        """Extract metadata and available formats for a single video."""

    @abstractmethod
    def extract_playlist_info(self, url: str) -> PlaylistInfo:
        """Extract metadata and entry list for a playlist."""
