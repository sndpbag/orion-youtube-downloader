"""Unit tests for exponential backoff retry and HTTP Range resume validation."""

from __future__ import annotations

import httpx
import pytest

from orion_downloader.core.exceptions import ResumeError
from orion_downloader.downloader.resume import (
    ResumeMetadata,
    build_range_headers,
    validate_range_response,
)
from orion_downloader.downloader.retry import RetryPolicy, async_retry, sync_retry


async def test_async_retry_succeeds_after_transient_errors() -> None:
    attempts = 0
    delays: list[float] = []

    async def fake_sleep(delay: float) -> None:
        delays.append(delay)

    async def flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise httpx.ConnectTimeout("timed out")
        return "ok"

    policy = RetryPolicy(max_retries=3, base_delay=1.0, max_delay=10.0, backoff_factor=2.0)
    result = await async_retry(flaky, policy, sleep_fn=fake_sleep)
    assert result == "ok"
    assert attempts == 3
    assert delays == [1.0, 2.0]


def test_sync_retry_stops_on_non_transient_error() -> None:
    attempts = 0

    def bad_op() -> str:
        nonlocal attempts
        attempts += 1
        raise ValueError("not transient")

    policy = RetryPolicy(max_retries=3, base_delay=0.1)
    with pytest.raises(ValueError):
        sync_retry(bad_op, policy, sleep_fn=lambda _: None)
    assert attempts == 1


def test_build_range_headers_and_validate_response() -> None:
    meta = ResumeMetadata(
        url="https://example.com/file.mp4",
        etag='"abc123"',
        total_size=100,
    )
    headers = build_range_headers(40, meta)
    assert headers == {"Range": "bytes=40-", "If-Range": '"abc123"'}

    resumed, total = validate_range_response(
        206,
        {"Content-Range": "bytes 40-99/100", "ETag": '"abc123"'},
        expected_offset=40,
        previous_metadata=meta,
    )
    assert resumed is True
    assert total == 100

    resumed_fresh, fresh_total = validate_range_response(
        200,
        {"Content-Length": "100"},
        expected_offset=40,
        previous_metadata=None,
    )
    assert resumed_fresh is False
    assert fresh_total == 100


def test_validate_range_response_rejects_mismatch() -> None:
    meta = ResumeMetadata(url="https://example.com/file.mp4", etag='"old"', total_size=100)

    with pytest.raises(ResumeError):
        validate_range_response(
            206,
            {"Content-Range": "bytes 40-99/100", "ETag": '"new"'},
            expected_offset=40,
            previous_metadata=meta,
        )

    with pytest.raises(ResumeError):
        validate_range_response(
            206,
            {"Content-Range": "bytes 10-99/100"},
            expected_offset=40,
            previous_metadata=None,
        )
