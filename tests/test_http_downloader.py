"""Tests for AsyncHttpDownloader including Range resume, retry, and SHA-256 verification."""

from __future__ import annotations

import hashlib
from pathlib import Path

import httpx
import pytest

from orion_downloader.core.exceptions import DownloadError, ResumeError
from orion_downloader.downloader.http_engine import AsyncHttpDownloader
from orion_downloader.downloader.progress import ProgressSnapshot
from orion_downloader.downloader.resume import ResumeMetadata, save_resume_metadata
from orion_downloader.downloader.retry import RetryPolicy


class RecordingReporter:
    def __init__(self) -> None:
        self.snapshots: list[ProgressSnapshot] = []
        self.finished = False

    def on_progress(self, snapshot: ProgressSnapshot) -> None:
        self.snapshots.append(snapshot)

    def finish(self) -> None:
        self.finished = True


async def test_http_downloader_fresh_and_checksum(tmp_path: Path) -> None:
    payload = b"Orion Media Stream Payload 0123456789" * 10
    expected_sha = hashlib.sha256(payload).hexdigest()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=payload,
            headers={"Content-Length": str(len(payload)), "ETag": '"v1"'},
        )

    transport = httpx.MockTransport(handler)
    downloader = AsyncHttpDownloader(
        chunk_size=64,
        client_factory=lambda: httpx.AsyncClient(transport=transport),
    )
    reporter = RecordingReporter()
    dest = tmp_path / "media.bin"

    saved = await downloader.download_file(
        "https://example.com/media.bin",
        dest,
        expected_sha256=expected_sha,
        reporter=reporter,
    )
    assert saved.read_bytes() == payload
    assert not Path(f"{dest}.part").exists()
    assert reporter.finished is True
    assert reporter.snapshots[-1].status == "finished"


async def test_http_downloader_resumes_partial_file(tmp_path: Path) -> None:
    full_payload = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    url = "https://example.com/video.mp4"
    dest = tmp_path / "video.mp4"
    part = Path(f"{dest}.part")
    part.write_bytes(full_payload[:10])
    save_resume_metadata(
        part,
        ResumeMetadata(url=url, etag='"etag-1"', total_size=len(full_payload)),
    )

    seen_ranges: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        rng = request.headers.get("Range")
        seen_ranges.append(rng)
        assert rng == "bytes=10-"
        remainder = full_payload[10:]
        return httpx.Response(
            206,
            content=remainder,
            headers={
                "Content-Range": f"bytes 10-{len(full_payload) - 1}/{len(full_payload)}",
                "Content-Length": str(len(remainder)),
                "ETag": '"etag-1"',
            },
        )

    transport = httpx.MockTransport(handler)
    downloader = AsyncHttpDownloader(
        chunk_size=8,
        client_factory=lambda: httpx.AsyncClient(transport=transport),
    )

    saved = await downloader.download_file(url, dest, resume=True)
    assert seen_ranges == ["bytes=10-"]
    assert saved.read_bytes() == full_payload


async def test_http_downloader_rejects_mismatched_etag_on_resume(tmp_path: Path) -> None:
    url = "https://example.com/video.mp4"
    dest = tmp_path / "video.mp4"
    part = Path(f"{dest}.part")
    part.write_bytes(b"partial")
    save_resume_metadata(part, ResumeMetadata(url=url, etag='"old"', total_size=20))

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            206,
            content=b"rest",
            headers={"Content-Range": "bytes 7-19/20", "ETag": '"changed"'},
        )

    transport = httpx.MockTransport(handler)
    downloader = AsyncHttpDownloader(
        retry_policy=RetryPolicy(max_retries=0),
        client_factory=lambda: httpx.AsyncClient(transport=transport),
    )

    with pytest.raises(ResumeError):
        await downloader.download_file(url, dest, resume=True)


async def test_http_downloader_retries_transient_error_and_cleans_on_bad_hash(
    tmp_path: Path,
) -> None:
    calls = 0
    payload = b"hello world"

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadTimeout("timeout", request=request)
        return httpx.Response(200, content=payload, headers={"Content-Length": str(len(payload))})

    transport = httpx.MockTransport(handler)
    downloader = AsyncHttpDownloader(
        retry_policy=RetryPolicy(max_retries=2, base_delay=0.0, max_delay=0.0),
        client_factory=lambda: httpx.AsyncClient(transport=transport),
    )

    dest = tmp_path / "check.bin"
    with pytest.raises(DownloadError, match="Checksum mismatch"):
        await downloader.download_file(
            "https://example.com/check.bin",
            dest,
            expected_sha256="0" * 64,
        )
    assert calls == 2
    assert not dest.exists()
    assert not Path(f"{dest}.part").exists()
