"""Progress tracking models, Rich reporter, and yt-dlp hook adapter."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from pydantic import BaseModel
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TaskID,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)


class ProgressSnapshot(BaseModel):
    """Represents a point-in-time download progress state."""

    filename: str
    downloaded_bytes: int = 0
    total_bytes: int | None = None
    speed_bytes_per_sec: float | None = None
    eta_seconds: float | None = None
    status: str = "downloading"

    @property
    def percent(self) -> float | None:
        """Return completion percentage (0-100) if total_bytes is known."""
        if self.total_bytes is None or self.total_bytes <= 0:
            return None
        return min(100.0, (self.downloaded_bytes / self.total_bytes) * 100.0)


class ProgressReporter(Protocol):
    """Protocol for progress observers."""

    def on_progress(self, snapshot: ProgressSnapshot) -> None:
        """Handle an updated progress snapshot."""
        ...

    def finish(self) -> None:
        """Finalize and clean up any active progress display."""
        ...


class NullProgressReporter:
    """No-op progress reporter for quiet mode or tests."""

    def on_progress(self, snapshot: ProgressSnapshot) -> None:
        return None

    def finish(self) -> None:
        return None


class RichProgressReporter:
    """Displays Rich download progress bars with speed and ETA."""

    def __init__(self, console: Console | None = None, *, enabled: bool = True) -> None:
        self._console = console or Console()
        self._enabled = enabled
        self._progress: Progress | None = None
        self._tasks: dict[str, TaskID] = {}

    def _ensure_started(self) -> Progress:
        if self._progress is None:
            self._progress = Progress(
                TextColumn("[bold cyan]{task.description}"),
                BarColumn(bar_width=32),
                TextColumn("[progress.percentage]{task.percentage:>5.1f}%"),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
                console=self._console,
                transient=False,
            )
            self._progress.start()
        return self._progress

    def on_progress(self, snapshot: ProgressSnapshot) -> None:
        """Update or create the Rich task row for the active file."""
        if not self._enabled:
            return

        progress = self._ensure_started()
        key = snapshot.filename
        if key not in self._tasks:
            label = key if len(key) <= 36 else f"...{key[-33:]}"
            self._tasks[key] = progress.add_task(label, total=snapshot.total_bytes)

        task_id = self._tasks[key]
        if snapshot.status == "finished":
            total = snapshot.total_bytes or snapshot.downloaded_bytes
            progress.update(
                task_id,
                total=total if total > 0 else None,
                completed=total,
            )
        else:
            progress.update(
                task_id,
                total=snapshot.total_bytes,
                completed=snapshot.downloaded_bytes,
            )

    def finish(self) -> None:
        """Stop the Rich progress display if active."""
        if self._progress is not None:
            self._progress.stop()
            self._progress = None
            self._tasks.clear()


def make_ytdlp_progress_hook(
    reporter: ProgressReporter | Callable[[ProgressSnapshot], None],
) -> Callable[[dict[str, Any]], None]:
    """Create a yt-dlp progress_hooks callback forwarding to a reporter."""

    def _hook(payload: dict[str, Any]) -> None:
        status = str(payload.get("status") or "downloading")
        filename = str(payload.get("filename") or payload.get("tmpfilename") or "media")
        downloaded = int(payload.get("downloaded_bytes") or 0)
        total_raw = payload.get("total_bytes") or payload.get("total_bytes_estimate")
        total = int(total_raw) if total_raw is not None else None
        speed_raw = payload.get("speed")
        speed = float(speed_raw) if speed_raw is not None else None
        eta_raw = payload.get("eta")
        eta = float(eta_raw) if eta_raw is not None else None

        snapshot = ProgressSnapshot(
            filename=filename,
            downloaded_bytes=downloaded,
            total_bytes=total,
            speed_bytes_per_sec=speed,
            eta_seconds=eta,
            status=status,
        )
        if callable(reporter):
            reporter(snapshot)
        else:
            reporter.on_progress(snapshot)

    return _hook
