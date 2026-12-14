# Changelog

All notable changes to **Orion YouTube Downloader (OYD)** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-14

### Added
- Clean modular Python 3.12+ architecture under `src/orion_downloader`.
- Typer + Rich CLI (`orion-dl`) with `--version`, `--help`, `--quiet`, `--verbose`, and an interactive guided menu when launched without arguments.
- YouTube metadata inspection (`info`), video downloading (`download`), audio extraction/conversion (`audio`), playlist inspection & batch downloading (`playlist info`, `playlist download`), subtitle listing/downloading (`subtitles`), and thumbnail saving (`thumbnail`).
- `yt-dlp` adapter layer (`extractors/youtube`) paired with an async HTTPX download engine supporting HTTP Range resume, sidecar metadata validation, exponential backoff retries, and SHA-256 verification.
- FFmpeg media processing integration (`processing/ffmpeg.py`, `processing/audio.py`) supporting MP3, M4A, and WAV output with bitrate selection and metadata preservation.
- SQLite download history repository (`history`, `history clear`) with duplicate detection for playlists.
- Persistent JSON configuration system (`config show`, `config set`, `config reset`).
- Diagnostics (`doctor`) and PyPI version checking (`update-check`).
- Unit and integration test suite (`pytest`), Ruff linting, mypy type checking, packaging (`pyproject.toml`), PyInstaller `.exe` build script, Inno Setup script, and winget manifest templates.
