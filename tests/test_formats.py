"""Unit tests for format selection and resolution summarization."""

from __future__ import annotations

from orion_downloader.core.models import MediaFormat
from orion_downloader.extractors.youtube.formats import (
    build_ytdlp_format_selector,
    filter_formats,
    select_best_format,
    summarize_resolutions,
)


def _sample_formats() -> list[MediaFormat]:
    return [
        MediaFormat(
            format_id="18",
            ext="mp4",
            resolution="360p",
            height=360,
            vcodec="avc1",
            acodec="mp4a",
            has_video=True,
            has_audio=True,
            tbr=500.0,
        ),
        MediaFormat(
            format_id="136",
            ext="mp4",
            resolution="720p",
            height=720,
            vcodec="avc1",
            acodec="none",
            has_video=True,
            has_audio=False,
            tbr=1500.0,
        ),
        MediaFormat(
            format_id="248",
            ext="webm",
            resolution="1080p",
            height=1080,
            vcodec="vp9",
            acodec="none",
            has_video=True,
            has_audio=False,
            tbr=2800.0,
        ),
        MediaFormat(
            format_id="140",
            ext="m4a",
            resolution="audio only",
            vcodec="none",
            acodec="mp4a",
            has_video=False,
            has_audio=True,
            tbr=128.0,
        ),
    ]


def test_build_ytdlp_format_selector() -> None:
    sel_best = build_ytdlp_format_selector("best", "mp4")
    assert "bestvideo[ext=mp4]" in sel_best

    sel_720 = build_ytdlp_format_selector("720p", "mp4")
    assert "height<=720" in sel_720

    sel_worst = build_ytdlp_format_selector("worst", "webm")
    assert "worstvideo[ext=webm]" in sel_worst


def test_filter_and_select_best_format() -> None:
    formats = _sample_formats()
    assert summarize_resolutions(formats) == ["1080p", "720p", "360p"]

    mp4_720 = select_best_format(formats, quality="720p", container="mp4")
    assert mp4_720 is not None
    assert mp4_720.format_id == "136"

    best_overall = select_best_format(formats, quality="best")
    assert best_overall is not None
    assert best_overall.format_id == "248"

    filtered = filter_formats(formats, quality="720p", container="mp4")
    assert [f.format_id for f in filtered] == ["18", "136"]
