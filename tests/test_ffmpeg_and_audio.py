"""Unit and integration tests for FFmpegProcessor and AudioProcessor."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from orion_downloader.core.exceptions import FFmpegError
from orion_downloader.processing.audio import AudioProcessor
from orion_downloader.processing.ffmpeg import FFmpegProcessor


def test_ffmpeg_processor_missing_binary_raises() -> None:
    proc = FFmpegProcessor(ffmpeg_bin="")
    # Force shutil.which to return None by monkeypatching inside test if needed
    proc._ffmpeg_bin = None
    orig_which = shutil.which
    try:
        shutil.which = lambda _: None  # type: ignore[assignment]
        with pytest.raises(FFmpegError, match="not found"):
            proc.require_ffmpeg()
    finally:
        shutil.which = orig_which


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg not installed on system")
def test_ffmpeg_real_synthetic_audio_conversion_and_probe(tmp_path: Path) -> None:
    """Integration test: generate a 1-second synthetic WAV tone and convert to MP3/M4A."""
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None

    source_wav = tmp_path / "tone.wav"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            str(source_wav),
        ],
        check=True,
        capture_output=True,
    )
    assert source_wav.exists() and source_wav.stat().st_size > 0

    audio_proc = AudioProcessor(FFmpegProcessor())
    mp3_out = audio_proc.convert(
        source_wav,
        tmp_path / "converted.mp3",
        audio_format="mp3",
        bitrate="192k",
        metadata={"title": "Orion Tone", "artist": "Orion Test"},
    )
    m4a_out = audio_proc.convert(
        source_wav,
        tmp_path / "converted.m4a",
        audio_format="m4a",
        bitrate="128k",
    )

    assert mp3_out.exists() and mp3_out.stat().st_size > 0
    assert m4a_out.exists() and m4a_out.stat().st_size > 0

    if shutil.which("ffprobe"):
        probed = FFmpegProcessor().probe_media(mp3_out)
        assert probed.get("format", {}).get("format_name") == "mp3"
