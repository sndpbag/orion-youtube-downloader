"""Retry policy and exponential backoff helpers for transient network errors."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from orion_downloader.constants import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_RETRY_BASE_DELAY,
    DEFAULT_RETRY_MAX_DELAY,
)


@dataclass(frozen=True)
class RetryPolicy:
    """Configuration for exponential backoff retries."""

    max_retries: int = DEFAULT_MAX_RETRIES
    base_delay: float = DEFAULT_RETRY_BASE_DELAY
    max_delay: float = DEFAULT_RETRY_MAX_DELAY
    backoff_factor: float = 2.0

    def delay_for_attempt(self, attempt: int) -> float:
        """Compute delay in seconds for 0-based retry attempt."""
        delay = self.base_delay * (self.backoff_factor**attempt)
        return float(min(self.max_delay, delay))


def is_transient_error(exc: BaseException) -> bool:
    """Return True if an exception represents a retryable transient network failure."""
    if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError, ConnectionError, TimeoutError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or 500 <= status < 600
    return False


async def async_retry[T](
    operation: Callable[[], Awaitable[T]],
    policy: RetryPolicy,
    *,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> T:
    """Execute an async callable with exponential backoff on transient failures."""
    attempt = 0
    while True:
        try:
            return await operation()
        except Exception as exc:
            if not is_transient_error(exc) or attempt >= policy.max_retries:
                raise
            delay = policy.delay_for_attempt(attempt)
            attempt += 1
            await sleep_fn(delay)


def sync_retry[T](
    operation: Callable[[], T],
    policy: RetryPolicy,
    *,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> T:
    """Execute a synchronous callable with exponential backoff on transient failures."""
    attempt = 0
    while True:
        try:
            return operation()
        except Exception as exc:
            if not is_transient_error(exc) or attempt >= policy.max_retries:
                raise
            delay = policy.delay_for_attempt(attempt)
            attempt += 1
            sleep_fn(delay)
