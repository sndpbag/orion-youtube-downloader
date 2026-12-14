"""Unit and smoke tests for the CustomTkinter desktop GUI and state helpers."""

from __future__ import annotations

from pathlib import Path

from orion_downloader.config import ConfigManager
from orion_downloader.core.manager import OrionManager
from orion_downloader.core.models import MediaFormat
from orion_downloader.database.db import DatabaseManager
from orion_downloader.downloader.progress import ProgressSnapshot
from orion_downloader.gui.app import OrionGuiApp
from orion_downloader.gui.state import (
    GuiProgressReporter,
    build_audio_preset_rows,
    build_video_format_rows,
    format_duration_clock,
    format_file_size,
    format_subscribers,
    format_upload_date,
    format_views,
)


def test_gui_formatters() -> None:
    assert format_duration_clock(None) == "--:--"
    assert format_duration_clock(767) == "12:47"
    assert format_duration_clock(3661) == "1:01:01"
    assert format_views(35428912) == "35,428,912 views"
    assert format_subscribers(12_400_000) == "12.4M subscribers"
    assert format_upload_date("20240315") == "Mar 15, 2024"
    assert "MB" in format_file_size(582 * 1024 * 1024)


def test_build_video_and_audio_format_rows() -> None:
    formats = [
        MediaFormat(
            format_id="137",
            ext="mp4",
            height=1080,
            vcodec="avc1.640028",
            acodec="none",
            has_video=True,
            has_audio=False,
            filesize=500_000_000,
        ),
        MediaFormat(
            format_id="248",
            ext="webm",
            height=1080,
            vcodec="vp9",
            acodec="none",
            has_video=True,
            has_audio=False,
            filesize=450_000_000,
        ),
        MediaFormat(
            format_id="313",
            ext="webm",
            height=2160,
            vcodec="vp9",
            acodec="none",
            has_video=True,
            has_audio=False,
            filesize=1_800_000_000,
        ),
        MediaFormat(
            format_id="140",
            ext="m4a",
            vcodec="none",
            acodec="mp4a.40.2",
            has_video=False,
            has_audio=True,
            filesize=12_000_000,
        ),
    ]
    rows = build_video_format_rows(formats)
    assert len(rows) == 2
    assert rows[0].quality_label == "2160p (4K)"
    assert rows[0].codec == "VP9"
    assert rows[1].quality_label == "1080p (HD)"
    assert rows[1].container == "MP4"
    assert rows[1].codec == "H.264"

    audio_rows = build_audio_preset_rows()
    assert len(audio_rows) == 5
    assert audio_rows[0].audio_format == "mp3"


def test_gui_progress_reporter_forwards_snapshots() -> None:
    seen: list[ProgressSnapshot] = []
    reporter = GuiProgressReporter(seen.append, min_interval_sec=0.0)
    reporter.on_progress(
        ProgressSnapshot(filename="demo.mp4", downloaded_bytes=50, total_bytes=100)
    )
    reporter.on_progress(
        ProgressSnapshot(
            filename="demo.mp4",
            downloaded_bytes=100,
            total_bytes=100,
            status="finished",
        )
    )
    assert len(seen) == 2
    assert seen[-1].status == "finished"


def test_gui_app_smoke_instantiation(tmp_path: Path) -> None:
    mgr = OrionManager(
        config_manager=ConfigManager(config_path=tmp_path / "config.json"),
        db_manager=DatabaseManager(db_path=tmp_path / "history.db"),
    )
    app = OrionGuiApp(manager=mgr)
    try:
        app.withdraw()
        app.update_idletasks()
        loader = app._options_card.loader
        loader.start_indeterminate("Fetching...")
        loader.set_progress(
            ProgressSnapshot(
                filename="test.mp4",
                downloaded_bytes=512,
                total_bytes=1024,
                speed_bytes_per_sec=256.0,
                eta_seconds=2.0,
            )
        )
        loader.set_progress(
            ProgressSnapshot(
                filename="test.mp4",
                downloaded_bytes=1024,
                total_bytes=1024,
                status="finished",
            )
        )
        loader.set_complete("test.mp4 (1.00 KB)")
        loader.set_error("Network error")
        loader.reset("Idle")
        views = (
            "home",
            "audio",
            "playlist",
            "subtitles",
            "thumbnail",
            "history",
            "settings",
            "help",
        )
        for key in views:
            app.show_view(key)
            app.update_idletasks()
    finally:
        app.destroy()
