"""Safe subprocess wrapper around FFmpeg and FFprobe."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from orion_downloader.core.exceptions import FFmpegError


class FFmpegProcessor:
    """Executes FFmpeg and FFprobe operations safely without shell invocation."""

    def __init__(
        self,
        ffmpeg_bin: str | None = None,
        ffprobe_bin: str | None = None,
    ) -> None:
        self._ffmpeg_bin = ffmpeg_bin
        self._ffprobe_bin = ffprobe_bin

    def require_ffmpeg(self) -> str:
        """Locate the ffmpeg executable or raise FFmpegError."""
        resolved = self._ffmpeg_bin or shutil.which("ffmpeg")
        if not resolved:
            raise FFmpegError(
                "FFmpeg executable not found on PATH.",
                suggestion="Install FFmpeg and add its bin directory to PATH.",
            )
        return resolved

    def require_ffprobe(self) -> str:
        """Locate the ffprobe executable or raise FFmpegError."""
        resolved = self._ffprobe_bin or shutil.which("ffprobe")
        if not resolved:
            raise FFmpegError(
                "FFprobe executable not found on PATH.",
                suggestion="Install FFmpeg (which includes ffprobe) and add it to PATH.",
            )
        return resolved

    def _run(self, cmd: list[str]) -> subprocess.CompletedProcess[str]:
        try:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
                encoding="utf-8",
                errors="replace",
            )
        except OSError as exc:
            raise FFmpegError(f"Failed to execute '{cmd[0]}': {exc}") from exc

        if completed.returncode != 0:
            err_tail = (completed.stderr or completed.stdout or "").strip()[-400:]
            raise FFmpegError(
                f"Command '{cmd[0]}' failed (exit code {completed.returncode}): {err_tail}"
            )
        return completed

    def get_version(self) -> str:
        """Return the first line of `ffmpeg -version`."""
        ffmpeg = self.require_ffmpeg()
        result = self._run([ffmpeg, "-version"])
        return result.stdout.splitlines()[0].strip() if result.stdout else "unknown"

    def convert_audio(
        self,
        input_path: Path,
        output_path: Path,
        audio_format: str,
        bitrate: str = "192k",
        metadata: dict[str, str] | None = None,
    ) -> Path:
        """Convert an audio or video file to mp3, m4a, or wav with optional metadata."""
        if not input_path.exists():
            raise FFmpegError(f"Input file does not exist: '{input_path}'.")

        ffmpeg = self.require_ffmpeg()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        codec_args: list[str]
        fmt = audio_format.lower()
        if fmt == "mp3":
            codec_args = ["-c:a", "libmp3lame", "-b:a", bitrate]
        elif fmt == "m4a":
            codec_args = ["-c:a", "aac", "-b:a", bitrate]
        elif fmt == "wav":
            codec_args = ["-c:a", "pcm_s16le"]
        else:
            raise FFmpegError(f"Unsupported audio format for FFmpeg conversion: '{audio_format}'.")

        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(input_path),
            "-vn",
            *codec_args,
        ]
        if metadata:
            for key, value in metadata.items():
                if value:
                    cmd.extend(["-metadata", f"{key}={value}"])
        cmd.append(str(output_path))

        self._run(cmd)
        if not output_path.exists() or output_path.stat().st_size == 0:
            raise FFmpegError(f"FFmpeg completed but output '{output_path}' is missing or empty.")
        return output_path

    def mux_streams(self, video_path: Path, audio_path: Path, output_path: Path) -> Path:
        """Mux separate video and audio streams into a single container without re-encoding."""
        if not video_path.exists() or not audio_path.exists():
            raise FFmpegError("Both video and audio input files must exist for muxing.")

        ffmpeg = self.require_ffmpeg()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-i",
            str(audio_path),
            "-c",
            "copy",
            str(output_path),
        ]
        self._run(cmd)
        return output_path

    def probe_media(self, media_path: Path) -> dict[str, Any]:
        """Inspect a media file using ffprobe and return parsed JSON."""
        if not media_path.exists():
            raise FFmpegError(f"Media file does not exist: '{media_path}'.")

        ffprobe = self.require_ffprobe()
        cmd = [
            ffprobe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(media_path),
        ]
        result = self._run(cmd)
        try:
            parsed = json.loads(result.stdout)
            return dict(parsed) if isinstance(parsed, dict) else {}
        except json.JSONDecodeError as exc:
            raise FFmpegError(f"Invalid JSON returned by ffprobe: {exc}") from exc
