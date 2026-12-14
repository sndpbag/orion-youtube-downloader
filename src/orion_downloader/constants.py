"""Application-wide constants and platform directory helpers."""

from __future__ import annotations

import os
from pathlib import Path

APP_DIR_NAME = "orion-downloader"
CONFIG_FILE_NAME = "config.json"
HISTORY_DB_NAME = "orion_history.db"

ALLOWED_YOUTUBE_HOSTS: frozenset[str] = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
        "www.youtu.be",
    }
)

SUPPORTED_VIDEO_CONTAINERS: tuple[str, ...] = ("mp4", "webm")
SUPPORTED_AUDIO_FORMATS: tuple[str, ...] = ("mp3", "m4a", "wav")
SUPPORTED_AUDIO_BITRATES: tuple[str, ...] = (
    "64k",
    "96k",
    "128k",
    "160k",
    "192k",
    "256k",
    "320k",
)
SUPPORTED_SUBTITLE_FORMATS: tuple[str, ...] = ("srt", "vtt")
SUPPORTED_QUALITIES: tuple[str, ...] = (
    "best",
    "2160p",
    "1440p",
    "1080p",
    "720p",
    "480p",
    "360p",
    "240p",
    "144p",
    "worst",
)

DEFAULT_REQUEST_TIMEOUT_SECONDS = 30.0
DEFAULT_CHUNK_SIZE_BYTES = 65536
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BASE_DELAY = 1.0
DEFAULT_RETRY_MAX_DELAY = 16.0
MAX_FILENAME_LENGTH = 180

WINDOWS_RESERVED_NAMES: frozenset[str] = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def get_app_data_dir() -> Path:
    """Return the platform-appropriate configuration and data directory."""
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg) if xdg else Path.home() / ".config"
    return base / APP_DIR_NAME


def get_default_download_dir() -> Path:
    """Return the default download directory path."""
    return Path.home() / "Downloads" / "Orion"
