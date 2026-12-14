"""Unit tests for SQLite database and download history repository."""

from __future__ import annotations

from orion_downloader.core.models import HistoryRecord
from orion_downloader.database.history import HistoryRepository


def test_history_crud_and_duplicate_detection(isolated_history_repo: HistoryRepository) -> None:
    repo = isolated_history_repo
    assert repo.count() == 0
    assert repo.has_completed("vid001") is False

    row_id = repo.add(
        HistoryRecord(
            video_id="vid001",
            title="First Video",
            output_filename="First Video.mp4",
            file_size=1024,
            status="completed",
            selected_format="720p/mp4",
            url="https://www.youtube.com/watch?v=vid001",
        )
    )
    assert row_id >= 1
    assert repo.count() == 1
    assert repo.has_completed("vid001") is True

    repo.add(
        HistoryRecord(
            video_id="vid002",
            title="Failed Video",
            output_filename="",
            file_size=0,
            status="failed",
            selected_format="best/mp4",
            url="https://www.youtube.com/watch?v=vid002",
        )
    )
    assert repo.has_completed("vid002") is False

    recent = repo.list_recent(limit=10)
    assert [r.video_id for r in recent] == ["vid002", "vid001"]
    assert len(repo.find_by_video_id("vid001")) == 1

    cleared = repo.clear()
    assert cleared == 2
    assert repo.count() == 0
