"""High-level audio conversion processor backed by FFmpegProcessor."""

from __future__ import annotations

from pathlib import Path

from orion_downloader.processing.ffmpeg import FFmpegProcessor
from orion_downloader.utils.files import safe_resolve_path, sanitize_filename
from orion_downloader.utils.validators import validate_audio_format, validate_bitrate


class AudioProcessor:
    """Validates audio conversion settings and delegates execution to FFmpegProcessor."""

    def __init__(self, ffmpeg: FFmpegProcessor | None = None) -> None:
        self._ffmpeg = ffmpeg or FFmpegProcessor()

    def convert(
        self,
        input_path: Path,
        output_path: Path,
        audio_format: str = "mp3",
        bitrate: str = "192k",
        metadata: dict[str, str] | None = None,
    ) -> Path:
        """Convert an audio or video file into the requested audio format."""
        norm_format = validate_audio_format(audio_format)
        norm_bitrate = validate_bitrate(bitrate)
        stem = sanitize_filename(output_path.stem or input_path.stem)
        safe_output = safe_resolve_path(output_path.parent, f"{stem}.{norm_format}")
        return self._ffmpeg.convert_audio(
            input_path=input_path,
            output_path=safe_output,
            audio_format=norm_format,
            bitrate=norm_bitrate,
            metadata=metadata,
        )
