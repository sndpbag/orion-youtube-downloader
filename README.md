# Orion YouTube Downloader (OYD)

A modular, production-quality Python 3.12+ command-line utility (`orion-dl`) for inspecting and downloading permitted YouTube videos, audio, playlists, subtitles, and thumbnails.

> **Important Notice & Compliance**
> Orion YouTube Downloader uses [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) as its media extraction backend alongside **HTTPX** for resilient HTTP Range downloads and **FFmpeg** for audio/media processing. It does **not** bypass DRM, authentication walls, private video restrictions, or paywalls. Users are solely responsible for complying with copyright laws and applicable platform Terms of Service.

---

## Features

- **Video Information (`info`)**: Title, video ID, channel, duration, description, thumbnail URL, verified formats, resolutions, video/audio codecs, and file sizes.
- **Video Download (`download`)**: Best quality or resolution selection (`720p`, `1080p`, etc.), `mp4`/`webm` containers, custom output directory and filename, Rich progress bar with speed & ETA, safe `.part` temporary files, HTTP Range resume, and SHA-256 verification.
- **Audio Extraction (`audio`)**: FFmpeg conversion to `mp3`, `m4a`, or `wav` with configurable bitrates (`64k`–`320k`) and metadata preservation.
- **Playlist Management (`playlist`)**: Inspect playlist entries, select specific items (`1,3,5-7`), batch download with duplicate detection, and inspect failed items.
- **Subtitles (`subtitles`)**: List manual and automatic subtitle languages and download/convert to `srt` or `vtt`.
- **Thumbnails (`thumbnail`)**: Download video thumbnails using async HTTPX with safe filename handling.
- **Download History (`history`)**: Local SQLite tracking (`orion_history.db`) with `history` and `history clear`.
- **Desktop GUI (`orion-gui` / `Orion-UI.exe`)**: Modern dark-mode CustomTkinter desktop interface with thumbnail previews, selectable quality/codec table, live progress bar, playlist/subtitle/history/settings views, and keyboard shortcuts.
- **Interactive Beginner Mode**: Run `orion-dl` with no arguments (or double-click `orion-dl.exe`) for a guided CLI menu.
- **Diagnostics & Updates (`doctor`, `update-check`)**: Check Python, `yt-dlp`, FFmpeg, JS runtime, configuration, and PyPI updates.

---

## Architecture

```text
orion-youtube-downloader/
├── src/orion_downloader/
│   ├── cli.py                   # Typer CLI entry point (orion-dl)
│   ├── interactive.py           # Guided interactive menu for beginners
│   ├── config.py                # Pydantic JSON configuration manager
│   ├── constants.py             # Defaults, allowed hosts, platform paths
│   ├── core/
│   │   ├── models.py            # Pydantic v2 domain models
│   │   ├── exceptions.py        # Typed OrionError hierarchy
│   │   ├── interfaces.py        # Protocol abstractions
│   │   └── manager.py           # OrionManager orchestrator
│   ├── extractors/youtube/
│   │   ├── extractor.py         # yt-dlp adapter
│   │   ├── metadata.py          # Pure normalization helpers
│   │   └── formats.py           # Quality/container format selection
│   ├── downloader/
│   │   ├── engine.py            # MediaDownloadEngine
│   │   ├── http_engine.py       # Async HTTPX downloader with Range resume
│   │   ├── progress.py          # Rich progress bar & hook bridge
│   │   ├── resume.py            # Byte-range & ETag validation
│   │   └── retry.py             # Exponential backoff retry policy
│   ├── processing/
│   │   ├── ffmpeg.py            # Safe FFmpeg/FFprobe subprocess wrapper
│   │   └── audio.py             # Audio conversion & validation
│   ├── playlist/manager.py      # Playlist selection & batch queue
│   ├── subtitles/manager.py     # Subtitle listing & SRT/VTT conversion
│   ├── database/
│   │   ├── db.py                # SQLite schema & connection management
│   │   └── history.py           # HistoryRepository CRUD & dedupe
│   └── utils/
│       ├── validators.py        # URL, domain, quality & item validators
│       ├── files.py             # Sanitization, path traversal guard, SHA-256
│       ├── logger.py            # Rich logging setup
│       └── system.py            # Diagnostics (doctor) & update check
├── tests/                       # Unit & integration tests (pytest)
├── docs/                        # Installation, Windows, architecture & release docs
└── scripts/                     # PyInstaller, Inno Setup & winget templates
```

---

## Requirements

- **Python 3.12+** (if installing from source or PyPI; **not required** when using the standalone Windows `.exe` or `winget` installer)
- **FFmpeg** on system `PATH` (required for HD video+audio merging and MP3/M4A/WAV conversion)
- **Deno or Node.js** (recommended for `yt-dlp` YouTube JS challenge support)

---

## Installation

### Option 1: Standalone Windows Executable (No Python Required)
Download `orion-dl.exe` or `Orion-Setup.exe` from GitHub Releases (see [docs/WINDOWS_SETUP.md](docs/WINDOWS_SETUP.md)).

### Option 2: Windows Package Manager (`winget`, once published)
```powershell
winget install Orion.YouTubeDownloader
```

### Option 3: PyPI / pip (Python 3.12+)
```powershell
pip install orion-youtube-downloader
```

### Option 4: From Source (Development)
```powershell
git clone https://github.com/sndpbag/orion-youtube-downloader.git
cd orion-youtube-downloader
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,build]"
```

---

## Usage Examples

```powershell
# Launch guided interactive menu (great for beginners)
orion-dl

# Inspect video metadata and verified formats
orion-dl info "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

# Download video
orion-dl download "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
orion-dl download "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --quality 720p --format mp4 --output ./downloads

# Extract audio
orion-dl audio "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --format mp3 --bitrate 192k

# Playlists
orion-dl playlist info "https://www.youtube.com/playlist?list=PL_EXAMPLE"
orion-dl playlist download "https://www.youtube.com/playlist?list=PL_EXAMPLE" --items 1,3,5

# Subtitles & Thumbnails
orion-dl subtitles "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --list
orion-dl subtitles "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --language en --format srt
orion-dl thumbnail "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
```

---

## CLI Commands

| Command | Description |
|---|---|
| `orion-dl` | Launch interactive guided menu |
| `orion-dl --version` | Show application version |
| `orion-dl --help` | Show CLI help |
| `orion-dl info URL` | Display video metadata and verified formats |
| `orion-dl download URL` | Download video (`--quality`, `--format`, `--output`, `--filename`, `--no-resume`) |
| `orion-dl audio URL` | Extract/convert audio (`--format`, `--bitrate`, `--output`, `--filename`) |
| `orion-dl playlist info URL` | List videos in a playlist |
| `orion-dl playlist download URL` | Batch download playlist items (`--items`, `--skip-existing`) |
| `orion-dl subtitles URL` | List or download subtitles (`--list`, `--language`, `--format`, `--auto`) |
| `orion-dl thumbnail URL` | Save the video thumbnail |
| `orion-dl history` | View SQLite download history |
| `orion-dl history clear` | Clear download history |
| `orion-dl config show` | Show active configuration |
| `orion-dl config set KEY VALUE` | Update a configuration setting |
| `orion-dl config reset` | Restore default configuration |
| `orion-dl doctor` | Verify Python, `yt-dlp`, FFmpeg, JS runtime, config, and DB |
| `orion-dl update-check` | Check PyPI for newer versions |

Global flags: `--quiet` (`-q`), `--verbose` (`-v`).

---

## Configuration

Configuration is stored as JSON in `%APPDATA%\orion-downloader\config.json` on Windows (or `~/.config/orion-downloader/config.json` on macOS/Linux):

```json
{
  "download_directory": "~/Downloads/Orion",
  "default_format": "best",
  "default_container": "mp4",
  "audio_format": "mp3",
  "audio_bitrate": "192k",
  "max_retries": 3,
  "concurrent_downloads": 2,
  "show_progress": true
}
```

Update settings via CLI:

```powershell
orion-dl config show
orion-dl config set default_container mp4
orion-dl config set audio_bitrate 320k
orion-dl config reset
```

---

## Troubleshooting

- **`FFmpeg executable not found on PATH`**: Install FFmpeg (e.g., `winget install Gyan.FFmpeg`), restart your terminal, and run `orion-dl doctor`.
- **YouTube extraction errors after platform updates**: Upgrade `yt-dlp` (`pip install -U yt-dlp`) or download the latest release executable.
- **Missing JS runtime warning**: Install Deno (`winget install DenoLand.Deno`) or Node.js (`winget install OpenJS.NodeJS.LTS`) and verify with `orion-dl doctor`.

---

## Development Setup & Testing

```powershell
.\.venv\Scripts\pytest -v
.\.venv\Scripts\ruff check src tests
.\.venv\Scripts\mypy src
```

---

## Contributing

Contributions are welcome! Please ensure all new code includes type hints, docstrings, unit tests with mocked network calls, and passes `pytest`, `ruff`, and `mypy`. Never submit DRM circumvention or access-control bypass logic.

---

## License

MIT License — see [LICENSE](LICENSE).
