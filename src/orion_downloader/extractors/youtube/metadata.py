"""Pure normalization helpers converting yt-dlp dictionaries to Pydantic models."""

from __future__ import annotations

from typing import Any

from orion_downloader.core.models import (
    MediaFormat,
    PlaylistEntry,
    PlaylistInfo,
    SubtitleTrack,
    VideoInfo,
)


def _safe_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_formats(raw_formats: list[dict[str, Any]] | None) -> list[MediaFormat]:
    formats: list[MediaFormat] = []
    if not raw_formats:
        return formats

    for item in raw_formats:
        format_id = str(item.get("format_id") or "")
        ext = str(item.get("ext") or "")
        if not format_id or not ext:
            continue

        vcodec = str(item.get("vcodec") or "none")
        acodec = str(item.get("acodec") or "none")
        has_video = vcodec != "none"
        has_audio = acodec != "none"

        height = _safe_int(item.get("height"))
        width = _safe_int(item.get("width"))
        resolution = str(item.get("resolution") or "")
        if not resolution:
            if height is not None:
                resolution = f"{height}p"
            elif has_audio and not has_video:
                resolution = "audio only"
            else:
                resolution = "unknown"

        filesize = _safe_int(item.get("filesize")) or _safe_int(item.get("filesize_approx"))
        formats.append(
            MediaFormat(
                format_id=format_id,
                ext=ext,
                resolution=resolution,
                height=height,
                width=width,
                fps=_safe_float(item.get("fps")),
                vcodec=vcodec,
                acodec=acodec,
                filesize=filesize,
                tbr=_safe_float(item.get("tbr")),
                has_video=has_video,
                has_audio=has_audio,
            )
        )
    return formats


def _parse_subtitle_map(
    raw_map: dict[str, list[dict[str, Any]]] | None,
    *,
    is_automatic: bool,
) -> list[SubtitleTrack]:
    tracks: list[SubtitleTrack] = []
    if not raw_map:
        return tracks

    for lang, candidates in sorted(raw_map.items()):
        if not isinstance(candidates, list) or not candidates:
            continue
        chosen = next(
            (c for c in candidates if str(c.get("ext") or "").lower() in {"vtt", "srt"}),
            candidates[0],
        )
        tracks.append(
            SubtitleTrack(
                language=lang,
                name=str(chosen.get("name") or lang),
                ext=str(chosen.get("ext") or "vtt"),
                url=str(chosen.get("url") or ""),
                is_automatic=is_automatic,
            )
        )
    return tracks


def parse_video_info(raw: dict[str, Any], fallback_url: str = "") -> VideoInfo:
    """Normalize a raw yt-dlp info dict into a VideoInfo model."""
    video_id = str(raw.get("id") or "")
    title = str(raw.get("title") or "Untitled Video")
    channel = str(
        raw.get("channel") or raw.get("uploader") or raw.get("uploader_id") or "Unknown"
    )
    webpage_url = str(
        raw.get("webpage_url")
        or raw.get("original_url")
        or fallback_url
        or f"https://www.youtube.com/watch?v={video_id}"
    )

    thumbnail = raw.get("thumbnail")
    if not thumbnail and isinstance(raw.get("thumbnails"), list) and raw["thumbnails"]:
        last_thumb = raw["thumbnails"][-1]
        if isinstance(last_thumb, dict):
            thumbnail = last_thumb.get("url")

    upload_date_raw = raw.get("upload_date")
    upload_date = str(upload_date_raw) if upload_date_raw else None

    return VideoInfo(
        video_id=video_id,
        title=title,
        channel=channel,
        duration=_safe_int(raw.get("duration")),
        view_count=_safe_int(raw.get("view_count")),
        upload_date=upload_date,
        channel_follower_count=_safe_int(raw.get("channel_follower_count")),
        description=str(raw.get("description") or ""),
        thumbnail_url=str(thumbnail) if thumbnail else None,
        webpage_url=webpage_url,
        formats=_parse_formats(raw.get("formats")),
        subtitles=_parse_subtitle_map(raw.get("subtitles"), is_automatic=False),
        automatic_captions=_parse_subtitle_map(
            raw.get("automatic_captions"), is_automatic=True
        ),
    )


def parse_playlist_info(raw: dict[str, Any], fallback_url: str = "") -> PlaylistInfo:
    """Normalize a raw yt-dlp playlist dict into a PlaylistInfo model."""
    playlist_id = str(raw.get("id") or "")
    title = str(raw.get("title") or "Untitled Playlist")
    channel = str(raw.get("channel") or raw.get("uploader") or "Unknown")
    webpage_url = str(raw.get("webpage_url") or fallback_url)

    entries: list[PlaylistEntry] = []
    raw_entries = raw.get("entries") or []
    for idx, entry in enumerate(raw_entries, start=1):
        if not isinstance(entry, dict):
            continue
        vid = str(entry.get("id") or "")
        if not vid:
            continue
        entry_url = str(
            entry.get("url")
            or entry.get("webpage_url")
            or f"https://www.youtube.com/watch?v={vid}"
        )
        if not entry_url.startswith("http"):
            entry_url = f"https://www.youtube.com/watch?v={vid}"
        entries.append(
            PlaylistEntry(
                index=idx,
                video_id=vid,
                title=str(entry.get("title") or f"Video {vid}"),
                url=entry_url,
                duration=_safe_int(entry.get("duration")),
                channel=str(entry.get("channel") or entry.get("uploader") or channel),
            )
        )

    return PlaylistInfo(
        playlist_id=playlist_id,
        title=title,
        channel=channel,
        webpage_url=webpage_url,
        entries=entries,
    )
