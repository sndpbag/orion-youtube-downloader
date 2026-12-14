"""Unit tests for URL, domain, quality, format, and playlist item validators."""

from __future__ import annotations

import pytest

from orion_downloader.core.exceptions import ValidationError
from orion_downloader.utils.validators import (
    extract_playlist_id,
    extract_video_id,
    parse_playlist_items,
    validate_audio_format,
    validate_bitrate,
    validate_container,
    validate_playlist_url,
    validate_quality,
    validate_subtitle_format,
    validate_youtube_url,
)


@pytest.mark.parametrize(
    ("url", "expected_id"),
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://m.youtube.com/watch?v=abc_123-XYZ&t=10s", "abc_123-XYZ"),
        ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ],
)
def test_valid_youtube_urls_and_video_ids(url: str, expected_id: str) -> None:
    assert validate_youtube_url(url) == url
    assert extract_video_id(url) == expected_id


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "ftp://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://evil-youtube.com/watch?v=dQw4w9WgXcQ",
        "https://vimeo.com/123456",
        "javascript:alert(1)",
    ],
)
def test_invalid_youtube_urls_rejected(bad_url: str) -> None:
    with pytest.raises(ValidationError):
        validate_youtube_url(bad_url)


def test_playlist_url_and_id_extraction() -> None:
    url = "https://www.youtube.com/playlist?list=PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf"
    assert validate_playlist_url(url) == url
    assert extract_playlist_id(url) == "PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf"

    with pytest.raises(ValidationError):
        validate_playlist_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")


def test_quality_and_format_validators() -> None:
    assert validate_quality("720P") == "720p"
    assert validate_quality("best") == "best"
    assert validate_container("MP4") == "mp4"
    assert validate_audio_format("MP3") == "mp3"
    assert validate_bitrate("192K") == "192k"
    assert validate_subtitle_format("SRT") == "srt"

    with pytest.raises(ValidationError):
        validate_quality("99999p")
    with pytest.raises(ValidationError):
        validate_container("avi")
    with pytest.raises(ValidationError):
        validate_audio_format("flac")
    with pytest.raises(ValidationError):
        validate_bitrate("999k")
    with pytest.raises(ValidationError):
        validate_subtitle_format("ass")


def test_parse_playlist_items() -> None:
    assert parse_playlist_items("1, 3, 5-7, 3") == [1, 3, 5, 6, 7]
    assert parse_playlist_items("2-4", max_items=5) == [2, 3, 4]

    with pytest.raises(ValidationError):
        parse_playlist_items("0")
    with pytest.raises(ValidationError):
        parse_playlist_items("5-2")
    with pytest.raises(ValidationError):
        parse_playlist_items("1-10", max_items=5)
