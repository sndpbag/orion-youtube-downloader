"""Unit tests for PlaylistManager and SubtitleManager."""

from __future__ import annotations

from pathlib import Path

import httpx

from orion_downloader.core.models import (
    DownloadRequest,
    DownloadResult,
    HistoryRecord,
    PlaylistEntry,
    PlaylistInfo,
    SubtitleTrack,
    VideoInfo,
)
from orion_downloader.database.history import HistoryRepository
from orion_downloader.downloader.http_engine import AsyncHttpDownloader
from orion_downloader.playlist.manager import PlaylistManager
from orion_downloader.subtitles.manager import SubtitleManager, srt_to_vtt, vtt_to_srt


def test_vtt_srt_roundtrip_conversion() -> None:
    vtt = (
        "WEBVTT\n"
        "Kind: captions\n"
        "Language: en\n\n"
        "00:00:01.000 --> 00:00:03.500 align:start position:0%\n"
        "<c>Hello</c> Orion\n\n"
        "00:04.000 --> 00:06.250\n"
        "Second line\n"
    )
    srt = vtt_to_srt(vtt)
    assert "1\n00:00:01,000 --> 00:00:03,500\nHello Orion" in srt
    assert "2\n00:00:04,000 --> 00:00:06,250\nSecond line" in srt

    back_to_vtt = srt_to_vtt(srt)
    assert back_to_vtt.startswith("WEBVTT")
    assert "00:00:01.000 --> 00:00:03.500" in back_to_vtt


def test_subtitle_manager_downloads_and_converts_vtt_to_srt(tmp_path: Path) -> None:
    class FakeExtractor:
        def extract_video_info(self, url: str) -> VideoInfo:
            return VideoInfo(
                video_id="dQw4w9WgXcQ",
                title="Subtitle Demo",
                webpage_url=url,
                subtitles=[
                    SubtitleTrack(
                        language="en",
                        name="English",
                        ext="vtt",
                        url="https://example.com/subs.vtt",
                        is_automatic=False,
                    )
                ],
            )

    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            content=b"WEBVTT\n\n00:00:00.500 --> 00:00:02.000\nHi there\n",
        )
    )
    http = AsyncHttpDownloader(client_factory=lambda: httpx.AsyncClient(transport=transport))
    sub_mgr = SubtitleManager(FakeExtractor(), http_downloader=http)  # type: ignore[arg-type]

    saved = sub_mgr.download_subtitle(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        tmp_path,
        language="en",
        fmt="srt",
    )
    assert saved.suffix == ".srt"
    assert "00:00:00,500 --> 00:00:02,000\nHi there" in saved.read_text(encoding="utf-8")


def test_playlist_manager_selection_dedupe_and_partial_failures(
    tmp_path: Path,
    isolated_history_repo: HistoryRepository,
) -> None:
    isolated_history_repo.add(
        HistoryRecord(
            video_id="vid11111111",
            title="Video 1",
            output_filename="Video 1.mp4",
            file_size=500,
            status="completed",
            selected_format="720p/mp4",
        )
    )

    class FakeExtractor:
        def extract_playlist_info(self, url: str) -> PlaylistInfo:
            return PlaylistInfo(
                playlist_id="PL999",
                title="Batch Test",
                webpage_url=url,
                entries=[
                    PlaylistEntry(
                        index=1,
                        video_id="vid11111111",
                        title="Video 1",
                        url="https://www.youtube.com/watch?v=vid11111111",
                    ),
                    PlaylistEntry(
                        index=2,
                        video_id="vid22222222",
                        title="Video 2",
                        url="https://www.youtube.com/watch?v=vid22222222",
                    ),
                    PlaylistEntry(
                        index=3,
                        video_id="vid33333333",
                        title="Video 3",
                        url="https://www.youtube.com/watch?v=vid33333333",
                    ),
                ],
            )

    class FakeDownloader:
        def download_video(
            self,
            request: DownloadRequest,
            reporter: object = None,
        ) -> DownloadResult:
            if "vid33333333" in request.url:
                raise RuntimeError("Network failure on item 3")
            out = request.output_dir / "Video 2.mp4"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"video-bytes")
            return DownloadResult(
                video_id="vid22222222",
                title="Video 2",
                output_path=out,
                file_size=len(b"video-bytes"),
                selected_format="720p/mp4",
            )

    mgr = PlaylistManager(
        FakeExtractor(),  # type: ignore[arg-type]
        FakeDownloader(),  # type: ignore[arg-type]
        isolated_history_repo,
    )
    report = mgr.download_playlist(
        "https://www.youtube.com/playlist?list=PL999",
        tmp_path,
        quality="720p",
        skip_existing=True,
    )
    assert report.total_selected == 3
    assert report.skipped_count == 1
    assert report.completed_count == 1
    assert report.failed_count == 1
