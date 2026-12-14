"""Subtitle listing, downloading, and SRT/VTT format conversion."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
from pathlib import Path

from orion_downloader.core.exceptions import DownloadError
from orion_downloader.core.models import SubtitleTrack
from orion_downloader.downloader.http_engine import AsyncHttpDownloader
from orion_downloader.downloader.progress import ProgressReporter
from orion_downloader.extractors.youtube.extractor import YouTubeExtractor
from orion_downloader.utils.files import safe_resolve_path, sanitize_filename
from orion_downloader.utils.validators import validate_subtitle_format, validate_youtube_url

_VTT_TIME_RE = re.compile(r"(\d{2}:)?(\d{2}:\d{2})\.(\d{3})")
_SRT_TIME_RE = re.compile(r"(\d{2}:\d{2}:\d{2}),(\d{3})")


def _format_timestamp(ms_total: int, *, srt: bool) -> str:
    ms_total = max(0, ms_total)
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    sep = "," if srt else "."
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{sep}{millis:03d}"


def vtt_to_srt(vtt_text: str) -> str:
    """Convert WebVTT text into clean SubRip (.srt) format."""
    lines = vtt_text.replace("\r\n", "\n").split("\n")
    blocks: list[str] = []
    current: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current:
                blocks.append("\n".join(current))
                current = []
            continue
        if stripped.startswith(("WEBVTT", "Kind:", "Language:", "NOTE", "STYLE")):
            continue
        current.append(line)
    if current:
        blocks.append("\n".join(current))

    srt_entries: list[str] = []
    cue_num = 1
    for block in blocks:
        block_lines = block.split("\n")
        ts_idx = next((i for i, ln in enumerate(block_lines) if "-->" in ln), None)
        if ts_idx is None:
            continue
        ts_line = block_lines[ts_idx]
        # Strip VTT cue settings after end timestamp (e.g. align:start position:0%)
        parts = ts_line.split("-->")
        if len(parts) != 2:
            continue
        start_raw = parts[0].strip()
        end_raw = parts[1].strip().split()[0]

        def _norm_ts(raw: str) -> str:
            m = _VTT_TIME_RE.match(raw)
            if not m:
                return raw.replace(".", ",")
            hours = m.group(1) or "00:"
            return f"{hours}{m.group(2)},{m.group(3)}"

        text_lines = [re.sub(r"<[^>]+>", "", ln) for ln in block_lines[ts_idx + 1 :] if ln.strip()]
        if not text_lines:
            continue
        cue_header = f"{cue_num}\n{_norm_ts(start_raw)} --> {_norm_ts(end_raw)}\n"
        srt_entries.append(cue_header + "\n".join(text_lines))
        cue_num += 1

    return "\n\n".join(srt_entries) + ("\n" if srt_entries else "")


def srt_to_vtt(srt_text: str) -> str:
    """Convert SubRip (.srt) text into WebVTT (.vtt) format."""
    normalized = srt_text.replace("\r\n", "\n").strip()
    if not normalized:
        return "WEBVTT\n\n"

    blocks = re.split(r"\n\s*\n", normalized)
    vtt_cues: list[str] = ["WEBVTT", ""]
    for block in blocks:
        lines = [ln for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        if lines[0].strip().isdigit() and len(lines) > 1:
            lines = lines[1:]
        if not lines or "-->" not in lines[0]:
            continue
        ts_line = _SRT_TIME_RE.sub(r"\1.\2", lines[0])
        vtt_cues.append("\n".join([ts_line, *lines[1:]]))
        vtt_cues.append("")
    return "\n".join(vtt_cues).rstrip() + "\n"


def json3_to_text(json3_text: str, *, target_format: str) -> str:
    """Convert YouTube json3 subtitle payload into srt or vtt."""
    data = json.loads(json3_text)
    events = data.get("events", [])
    is_srt = target_format == "srt"
    cues: list[str] = [] if is_srt else ["WEBVTT", ""]
    cue_num = 1
    for event in events:
        if not isinstance(event, dict) or "segs" not in event:
            continue
        start_ms = int(event.get("tStartMs", 0))
        dur_ms = int(event.get("dDurationMs", 2000))
        text = "".join(str(seg.get("utf8", "")) for seg in event.get("segs", [])).strip()
        if not text:
            continue
        start_ts = _format_timestamp(start_ms, srt=is_srt)
        end_ts = _format_timestamp(start_ms + dur_ms, srt=is_srt)
        if is_srt:
            cues.append(f"{cue_num}\n{start_ts} --> {end_ts}\n{text}")
            cue_num += 1
        else:
            cues.append(f"{start_ts} --> {end_ts}\n{text}\n")
    return ("\n\n".join(cues) if is_srt else "\n".join(cues)).rstrip() + "\n"


class SubtitleManager:
    """Inspects and downloads available subtitle tracks."""

    def __init__(
        self,
        extractor: YouTubeExtractor,
        http_downloader: AsyncHttpDownloader | None = None,
    ) -> None:
        self._extractor = extractor
        self._http = http_downloader or AsyncHttpDownloader()

    def list_subtitles(self, url: str) -> tuple[list[SubtitleTrack], list[SubtitleTrack]]:
        """Return (manual_subtitles, automatic_captions) for a video URL."""
        cleaned = validate_youtube_url(url)
        info = self._extractor.extract_video_info(cleaned)
        return info.subtitles, info.automatic_captions

    def download_subtitle(
        self,
        url: str,
        output_dir: Path,
        *,
        language: str = "en",
        fmt: str = "srt",
        include_auto: bool = True,
        reporter: ProgressReporter | None = None,
    ) -> Path:
        """Download a subtitle track in the requested language and convert to srt or vtt."""
        cleaned = validate_youtube_url(url)
        target_fmt = validate_subtitle_format(fmt)
        lang_norm = language.strip().lower()

        info = self._extractor.extract_video_info(cleaned)
        track = next((t for t in info.subtitles if t.language.lower() == lang_norm), None)
        if track is None and include_auto:
            track = next(
                (t for t in info.automatic_captions if t.language.lower() == lang_norm),
                None,
            )

        if track is None:
            available = sorted(
                {t.language for t in info.subtitles}
                | ({t.language for t in info.automatic_captions} if include_auto else set())
            )
            avail_text = ", ".join(available) if available else "none"
            raise DownloadError(
                f"Subtitle language '{language}' is not available for '{info.title}'.",
                suggestion=f"Available languages: {avail_text}",
            )

        if not track.url:
            raise DownloadError(
                f"Subtitle track '{track.language}' has no downloadable URL."
            )

        stem = sanitize_filename(
            f"{info.title}.{track.language}",
            fallback=f"{info.video_id}.{track.language}",
        )
        raw_ext = track.ext.lower() or "vtt"
        raw_path = safe_resolve_path(output_dir, f"{stem}.{raw_ext}.raw")
        final_path = safe_resolve_path(output_dir, f"{stem}.{target_fmt}")

        asyncio.run(
            self._http.download_file(
                track.url,
                raw_path,
                resume=False,
                reporter=reporter,
            )
        )

        raw_text = raw_path.read_text(encoding="utf-8", errors="replace")
        if raw_ext == target_fmt:
            converted = raw_text
        elif raw_ext == "vtt" and target_fmt == "srt":
            converted = vtt_to_srt(raw_text)
        elif raw_ext == "srt" and target_fmt == "vtt":
            converted = srt_to_vtt(raw_text)
        elif raw_ext == "json3":
            converted = json3_to_text(raw_text, target_format=target_fmt)
        else:
            # Fallback: write WebVTT or raw content cleanly if format is VTT-like
            is_vtt_to_srt = target_fmt == "srt" and "WEBVTT" in raw_text
            converted = vtt_to_srt(raw_text) if is_vtt_to_srt else raw_text

        final_path.write_text(converted, encoding="utf-8")
        with contextlib.suppress(OSError):
            raw_path.unlink()
        return final_path
