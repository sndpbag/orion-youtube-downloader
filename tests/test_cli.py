"""CLI tests using Typer CliRunner and isolated temporary manager."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from orion_downloader import __app_name__, __version__
from orion_downloader.cli import app, reset_manager_factory, set_manager_factory
from orion_downloader.config import ConfigManager
from orion_downloader.core.manager import OrionManager
from orion_downloader.core.models import (
    DownloadRequest,
    DownloadResult,
    MediaFormat,
    PlaylistEntry,
    PlaylistInfo,
    SubtitleTrack,
    VideoInfo,
)
from orion_downloader.database.db import DatabaseManager

runner = CliRunner()


def _build_test_manager(tmp_path: Path) -> OrionManager:
    cfg_mgr = ConfigManager(config_path=tmp_path / "config.json")
    db_mgr = DatabaseManager(db_path=tmp_path / "history.db")

    class FakeExtractor:
        def extract_video_info(self, url: str) -> VideoInfo:
            return VideoInfo(
                video_id="dQw4w9WgXcQ",
                title="Test Orion Video",
                channel="Orion Lab",
                duration=125,
                description="Mocked video metadata",
                thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
                webpage_url=url,
                formats=[
                    MediaFormat(
                        format_id="22",
                        ext="mp4",
                        resolution="720p",
                        height=720,
                        vcodec="avc1",
                        acodec="mp4a",
                        has_video=True,
                        has_audio=True,
                        filesize=1024000,
                    )
                ],
                subtitles=[
                    SubtitleTrack(language="en", name="English", ext="srt", url="https://x/en.srt")
                ],
            )

        def extract_playlist_info(self, url: str) -> PlaylistInfo:
            return PlaylistInfo(
                playlist_id="PL_TEST",
                title="Orion Test Playlist",
                webpage_url=url,
                entries=[
                    PlaylistEntry(
                        index=1,
                        video_id="dQw4w9WgXcQ",
                        title="Test Orion Video",
                        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                        duration=125,
                    )
                ],
            )

    class FakeDownloader:
        def download_video(self, request: DownloadRequest, reporter: Any = None) -> DownloadResult:
            out = request.output_dir / "Test Orion Video.mp4"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"mp4data")
            return DownloadResult(
                video_id="dQw4w9WgXcQ",
                title="Test Orion Video",
                output_path=out,
                file_size=7,
                selected_format=f"{request.quality}/{request.container}",
            )

        def download_audio(self, request: DownloadRequest, reporter: Any = None) -> DownloadResult:
            out = request.output_dir / f"Test Orion Video.{request.audio_format}"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"audiodata")
            return DownloadResult(
                video_id="dQw4w9WgXcQ",
                title="Test Orion Video",
                output_path=out,
                file_size=9,
                selected_format=f"{request.audio_format}/{request.audio_bitrate}",
            )

        def download_thumbnail(
            self,
            url: str,
            output_dir: Path,
            filename: str | None = None,
            reporter: Any = None,
        ) -> DownloadResult:
            out = output_dir / f"{filename or 'thumb'}.jpg"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"jpgdata")
            return DownloadResult(
                video_id="dQw4w9WgXcQ",
                title="Test Orion Video",
                output_path=out,
                file_size=7,
                selected_format="thumbnail/jpg",
            )

    return OrionManager(
        config_manager=cfg_mgr,
        db_manager=db_mgr,
        extractor=FakeExtractor(),  # type: ignore[arg-type]
        downloader=FakeDownloader(),  # type: ignore[arg-type]
    )


def test_cli_version_and_help() -> None:
    res = runner.invoke(app, ["--version"])
    assert res.exit_code == 0
    assert f"{__app_name__} v{__version__}" in res.stdout

    help_res = runner.invoke(app, ["--help"])
    assert help_res.exit_code == 0
    assert "download" in help_res.stdout
    assert "doctor" in help_res.stdout


def test_cli_info_download_audio_history_config_doctor(tmp_path: Path) -> None:
    manager = _build_test_manager(tmp_path)
    set_manager_factory(lambda: manager)
    try:
        info_res = runner.invoke(app, ["info", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"])
        assert info_res.exit_code == 0
        assert "Test Orion Video" in info_res.stdout

        dl_res = runner.invoke(
            app,
            [
                "download",
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "--quality",
                "720p",
                "--output",
                str(tmp_path / "out"),
            ],
        )
        assert dl_res.exit_code == 0
        assert "Download complete" in dl_res.stdout

        audio_res = runner.invoke(
            app,
            [
                "audio",
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "--format",
                "mp3",
                "--bitrate",
                "192k",
                "--output",
                str(tmp_path / "out"),
            ],
        )
        assert audio_res.exit_code == 0
        assert "Audio saved" in audio_res.stdout

        thumb_res = runner.invoke(
            app,
            [
                "thumbnail",
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "--output",
                str(tmp_path / "out"),
            ],
        )
        assert thumb_res.exit_code == 0
        assert "Thumbnail saved" in thumb_res.stdout

        pl_res = runner.invoke(
            app,
            ["playlist", "info", "https://www.youtube.com/playlist?list=PL_TEST"],
        )
        assert pl_res.exit_code == 0
        assert "Orion Test Playlist" in pl_res.stdout

        sub_res = runner.invoke(
            app,
            ["subtitles", "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "--list"],
        )
        assert sub_res.exit_code == 0
        assert "English" in sub_res.stdout

        hist_res = runner.invoke(app, ["history"])
        assert hist_res.exit_code == 0
        assert "dQw4w9WgXcQ" in hist_res.stdout

        clear_res = runner.invoke(app, ["history", "clear", "--yes"])
        assert clear_res.exit_code == 0
        assert "Cleared 2 history record(s)" in clear_res.stdout

        cfg_set = runner.invoke(app, ["config", "set", "audio_bitrate", "320k"])
        assert cfg_set.exit_code == 0
        cfg_show = runner.invoke(app, ["config", "show"])
        assert cfg_show.exit_code == 0
        assert "320k" in cfg_show.stdout

        doc_res = runner.invoke(app, ["doctor"])
        assert doc_res.exit_code == 0
        assert "Python Runtime" in doc_res.stdout
    finally:
        reset_manager_factory()
