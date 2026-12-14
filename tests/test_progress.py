"""Unit tests for ProgressSnapshot and yt-dlp progress hook bridge."""

from __future__ import annotations

from orion_downloader.downloader.progress import (
    ProgressSnapshot,
    make_ytdlp_progress_hook,
)


def test_progress_snapshot_percent_and_hook() -> None:
    snap = ProgressSnapshot(filename="demo.mp4", downloaded_bytes=50, total_bytes=200)
    assert snap.percent == 25.0

    collected: list[ProgressSnapshot] = []
    hook = make_ytdlp_progress_hook(collected.append)
    hook(
        {
            "status": "downloading",
            "filename": "demo.mp4",
            "downloaded_bytes": 1024,
            "total_bytes_estimate": 2048,
            "speed": 512.0,
            "eta": 2.0,
        }
    )
    hook(
        {
            "status": "finished",
            "filename": "demo.mp4",
            "downloaded_bytes": 2048,
            "total_bytes": 2048,
        }
    )

    assert len(collected) == 2
    assert collected[0].percent == 50.0
    assert collected[0].speed_bytes_per_sec == 512.0
    assert collected[1].status == "finished"
    assert collected[1].percent == 100.0
