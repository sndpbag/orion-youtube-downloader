"""Asynchronous HTTPX downloader with Range resume, exponential backoff, and SHA-256 check."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

import httpx

from orion_downloader.constants import (
    DEFAULT_CHUNK_SIZE_BYTES,
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
)
from orion_downloader.core.exceptions import DownloadError, ResumeError
from orion_downloader.downloader.progress import (
    NullProgressReporter,
    ProgressReporter,
    ProgressSnapshot,
)
from orion_downloader.downloader.resume import (
    ResumeMetadata,
    build_range_headers,
    load_resume_metadata,
    save_resume_metadata,
    sidecar_path_for,
    validate_range_response,
)
from orion_downloader.downloader.retry import RetryPolicy, async_retry
from orion_downloader.utils.files import cleanup_temp_files, compute_sha256


class AsyncHttpDownloader:
    """Downloads direct media/asset URLs safely using HTTPX streaming."""

    def __init__(
        self,
        *,
        timeout: float = DEFAULT_REQUEST_TIMEOUT_SECONDS,
        chunk_size: int = DEFAULT_CHUNK_SIZE_BYTES,
        retry_policy: RetryPolicy | None = None,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
    ) -> None:
        self._timeout = timeout
        self._chunk_size = chunk_size
        self._retry_policy = retry_policy or RetryPolicy()
        self._client_factory = client_factory

    def _create_client(self) -> httpx.AsyncClient:
        if self._client_factory is not None:
            return self._client_factory()
        return httpx.AsyncClient(
            timeout=httpx.Timeout(self._timeout),
            follow_redirects=True,
        )

    async def download_file(
        self,
        url: str,
        destination: Path,
        *,
        resume: bool = True,
        expected_sha256: str | None = None,
        reporter: ProgressReporter | None = None,
    ) -> Path:
        """Download a URL to destination safely using a .part file and optional Range resume."""
        destination.parent.mkdir(parents=True, exist_ok=True)
        part_path = Path(f"{destination}.part")
        sidecar = sidecar_path_for(part_path)
        active_reporter = reporter or NullProgressReporter()

        if not resume:
            cleanup_temp_files(part_path, sidecar)

        async def _attempt_download() -> Path:
            async with self._create_client() as client:
                existing_offset = part_path.stat().st_size if (resume and part_path.exists()) else 0
                prev_meta = load_resume_metadata(part_path) if existing_offset > 0 else None

                if existing_offset > 0 and prev_meta is not None and prev_meta.url != url:
                    raise ResumeError(
                        "Partial file URL does not match requested URL.",
                        suggestion="Re-run with --no-resume to restart cleanly.",
                    )

                headers = build_range_headers(existing_offset, prev_meta)
                async with client.stream("GET", url, headers=headers) as response:
                    if response.status_code == 416 and existing_offset > 0:
                        # Server says offset is already at/beyond EOF; verify against known size
                        if prev_meta and prev_meta.total_size == existing_offset:
                            part_path.replace(destination)
                            cleanup_temp_files(sidecar)
                            return destination
                        raise ResumeError(
                            "Server returned HTTP 416 Range Not Satisfiable.",
                            suggestion="Re-run with --no-resume.",
                        )

                    response.raise_for_status()

                    if existing_offset > 0:
                        resumed, total_size = validate_range_response(
                            response.status_code,
                            response.headers,
                            existing_offset,
                            prev_meta,
                        )
                    else:
                        resumed = False
                        cl = response.headers.get("content-length")
                        total_size = int(cl) if cl and cl.isdigit() else None

                    if not resumed:
                        existing_offset = 0
                        cleanup_temp_files(part_path, sidecar)

                    meta = ResumeMetadata(
                        url=url,
                        etag=response.headers.get("etag"),
                        last_modified=response.headers.get("last-modified"),
                        total_size=total_size,
                    )
                    save_resume_metadata(part_path, meta)

                    mode = "ab" if resumed else "wb"
                    downloaded = existing_offset
                    started_at = time.monotonic()

                    with part_path.open(mode) as handle:
                        async for chunk in response.aiter_bytes(self._chunk_size):
                            if not chunk:
                                continue
                            handle.write(chunk)
                            downloaded += len(chunk)
                            elapsed = max(0.001, time.monotonic() - started_at)
                            speed = (downloaded - existing_offset) / elapsed
                            eta = (
                                (total_size - downloaded) / speed
                                if (total_size and speed > 0)
                                else None
                            )
                            active_reporter.on_progress(
                                ProgressSnapshot(
                                    filename=destination.name,
                                    downloaded_bytes=downloaded,
                                    total_bytes=total_size,
                                    speed_bytes_per_sec=speed,
                                    eta_seconds=eta,
                                    status="downloading",
                                )
                            )

                    if total_size is not None and downloaded != total_size:
                        raise DownloadError(
                            f"Incomplete download: expected {total_size} bytes, got {downloaded}.",
                        )

                    active_reporter.on_progress(
                        ProgressSnapshot(
                            filename=destination.name,
                            downloaded_bytes=downloaded,
                            total_bytes=total_size or downloaded,
                            status="finished",
                        )
                    )

            if expected_sha256 is not None:
                actual_hash = compute_sha256(part_path)
                if actual_hash.lower() != expected_sha256.lower():
                    cleanup_temp_files(part_path, sidecar)
                    raise DownloadError(
                        f"Checksum mismatch for {destination.name}: "
                        f"expected {expected_sha256}, got {actual_hash}."
                    )

            part_path.replace(destination)
            cleanup_temp_files(sidecar)
            return destination

        try:
            return await async_retry(_attempt_download, self._retry_policy)
        except (DownloadError, ResumeError):
            raise
        except httpx.HTTPError as exc:
            raise DownloadError(f"HTTP download failed for '{url}': {exc}") from exc
        except OSError as exc:
            raise DownloadError(f"File error while downloading '{destination}': {exc}") from exc
        finally:
            active_reporter.finish()
