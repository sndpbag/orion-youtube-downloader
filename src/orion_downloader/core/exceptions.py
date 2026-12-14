"""Custom exception hierarchy for Orion YouTube Downloader."""

from __future__ import annotations


class OrionError(Exception):
    """Base exception for all Orion YouTube Downloader errors."""

    def __init__(self, message: str, suggestion: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.suggestion = suggestion


class ValidationError(OrionError):
    """Raised when user input, URLs, paths, or parameters fail validation."""


class ExtractionError(OrionError):
    """Raised when metadata or stream extraction fails."""


class UnsupportedContentError(OrionError):
    """Raised when content is DRM-protected, private, unavailable, or unsupported."""


class DownloadError(OrionError):
    """Raised when downloading media or auxiliary assets fails."""


class ResumeError(DownloadError):
    """Raised when resuming an interrupted download is unsafe or incompatible."""


class FFmpegError(OrionError):
    """Raised when FFmpeg/FFprobe is missing or media processing fails."""


class ConfigError(OrionError):
    """Raised when loading, validating, or persisting configuration fails."""


class DatabaseError(OrionError):
    """Raised when SQLite history storage operations fail."""
