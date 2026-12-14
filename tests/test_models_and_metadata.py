"""Unit tests for Pydantic models and yt-dlp metadata normalization."""

from __future__ import annotations

from typing import Any

from orion_downloader.extractors.youtube.extractor import YouTubeExtractor
from orion_downloader.extractors.youtube.metadata import (
    parse_playlist_info,
    parse_video_info,
)


def test_parse_video_info_normalizes_formats_and_subtitles() -> None:
    raw: dict[str, Any] = {
        "id": "dQw4w9WgXcQ",
        "title": "Sample Video",
        "channel": "Orion Channel",
        "duration": 212,
        "description": "Test description",
        "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg",
        "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "formats": [
            {
                "format_id": "137",
                "ext": "mp4",
                "height": 1080,
                "width": 1920,
                "fps": 30,
                "vcodec": "avc1.640028",
                "acodec": "none",
                "filesize": 50_000_000,
                "tbr": 2500.0,
            },
            {
                "format_id": "140",
                "ext": "m4a",
                "vcodec": "none",
                "acodec": "mp4a.40.2",
                "filesize_approx": 3_200_000,
                "tbr": 128.0,
            },
        ],
        "subtitles": {
            "en": [{"ext": "vtt", "url": "https://example.com/en.vtt", "name": "English"}]
        },
        "automatic_captions": {
            "bn": [{"ext": "vtt", "url": "https://example.com/bn.vtt", "name": "Bengali"}]
        },
    }

    info = parse_video_info(raw)
    assert info.video_id == "dQw4w9WgXcQ"
    assert info.channel == "Orion Channel"
    assert len(info.formats) == 2
    assert info.formats[0].has_video is True
    assert info.formats[0].has_audio is False
    assert info.formats[0].resolution == "1080p"
    assert info.formats[1].has_audio is True
    assert info.formats[1].resolution == "audio only"
    assert info.subtitles[0].language == "en"
    assert info.automatic_captions[0].is_automatic is True


def test_parse_playlist_info_and_extractor_mock() -> None:
    raw_playlist: dict[str, Any] = {
        "id": "PL12345",
        "title": "Python Tutorials",
        "uploader": "Code Channel",
        "webpage_url": "https://www.youtube.com/playlist?list=PL12345",
        "entries": [
            {"id": "vid11111111", "title": "Part 1", "duration": 120},
            {"id": "vid22222222", "title": "Part 2", "duration": 240},
        ],
    }

    class FakeYdl:
        def __init__(self, opts: dict[str, Any]) -> None:
            self.opts = opts

        def __enter__(self) -> FakeYdl:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def extract_info(self, url: str, download: bool = False) -> dict[str, Any]:
            assert download is False
            return raw_playlist

    extractor = YouTubeExtractor(ydl_factory=FakeYdl)
    playlist = extractor.extract_playlist_info("https://www.youtube.com/playlist?list=PL12345")
    assert playlist.playlist_id == "PL12345"
    assert len(playlist.entries) == 2
    assert playlist.entries[0].url == "https://www.youtube.com/watch?v=vid11111111"

    parsed = parse_playlist_info(raw_playlist)
    assert parsed.title == "Python Tutorials"
