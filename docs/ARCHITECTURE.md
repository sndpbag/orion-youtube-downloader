# Architecture Overview

Orion YouTube Downloader (OYD) follows a layered, modular architecture designed for testability, maintainability, and strict separation of concerns.

## Layers

1. **CLI & Interactive Layer (`cli.py`, `interactive.py`)**
   - Uses `Typer` for command parsing and `Rich` for structured tables, progress bars, and error panels.
   - Delegates all business operations to `OrionManager`.
   - Launches an interactive guided menu when `orion-dl` is invoked with no subcommand.

2. **Core Orchestration (`core/manager.py`, `core/models.py`, `core/exceptions.py`, `core/interfaces.py`)**
   - Defines Pydantic v2 models (`VideoInfo`, `MediaFormat`, `PlaylistInfo`, `DownloadRequest`, `DownloadResult`, `HistoryRecord`, `DoctorCheck`, `UpdateCheckResult`).
   - Defines `Protocol` interfaces and typed `OrionError` subclasses.

3. **Extractor Adapter (`extractors/youtube/`)**
   - `YouTubeExtractor` wraps `yt_dlp.YoutubeDL` behind `BaseExtractor` with an injectable `ydl_factory` for deterministic unit testing.
   - `metadata.py` contains pure transformation functions (`parse_video_info`, `parse_playlist_info`).
   - `formats.py` builds verified format selector expressions and ranks available formats.

4. **Download Engine (`downloader/`)**
   - `AsyncHttpDownloader` uses `httpx.AsyncClient` for direct media/thumbnail/subtitle downloads with HTTP Range resume (`resume.py`), sidecar ETag/Last-Modified validation, exponential backoff retries (`retry.py`), safe `.part` files, and SHA-256 verification.
   - `MediaDownloadEngine` orchestrates `yt-dlp` video/audio downloads with `RichProgressReporter` (`progress.py`).

5. **Media Processing (`processing/`)**
   - `FFmpegProcessor` executes `ffmpeg` and `ffprobe` safely via `subprocess.run` argument lists (never `shell=True`).
   - `AudioProcessor` handles validated MP3, M4A, and WAV conversions with bitrate and metadata tags.

6. **Managers & Persistence (`playlist/`, `subtitles/`, `database/`)**
   - `PlaylistManager` supports item selection, duplicate checks via SQLite history, and resilient batch reporting.
   - `SubtitleManager` lists tracks and converts between WebVTT, SRT, and JSON3.
   - `DatabaseManager` and `HistoryRepository` persist download records in SQLite (`orion_history.db`).
