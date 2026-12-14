"""Repository for querying and mutating download history records."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from orion_downloader.core.models import DownloadStatus, HistoryRecord
from orion_downloader.database.db import DatabaseManager


class HistoryRepository:
    """CRUD operations over the SQLite `downloads` table."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager
        self._db.initialize()

    def add(self, record: HistoryRecord) -> int:
        """Insert a download history entry and return its new row ID."""
        iso_date = record.download_date.astimezone(UTC).isoformat()
        with self._db.connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO downloads (
                    video_id, title, output_filename, download_date,
                    file_size, status, selected_format, url
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.video_id,
                    record.title,
                    record.output_filename,
                    iso_date,
                    record.file_size,
                    record.status,
                    record.selected_format,
                    record.url,
                ),
            )
            return int(cursor.lastrowid or 0)

    def list_recent(self, limit: int = 20) -> list[HistoryRecord]:
        """Return recent history entries ordered newest first."""
        safe_limit = max(1, min(limit, 500))
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, video_id, title, output_filename, download_date,
                       file_size, status, selected_format, url
                FROM downloads
                ORDER BY id DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()

        return [self._row_to_model(row) for row in rows]

    def find_by_video_id(self, video_id: str) -> list[HistoryRecord]:
        """Return all history records matching video_id."""
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, video_id, title, output_filename, download_date,
                       file_size, status, selected_format, url
                FROM downloads
                WHERE video_id = ?
                ORDER BY id DESC
                """,
                (video_id,),
            ).fetchall()
        return [self._row_to_model(row) for row in rows]

    def has_completed(self, video_id: str) -> bool:
        """Return True if video_id already has a completed download record."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM downloads
                WHERE video_id = ? AND status = 'completed'
                LIMIT 1
                """,
                (video_id,),
            ).fetchone()
        return row is not None

    def clear(self) -> int:
        """Delete all history records and return number of deleted rows."""
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM downloads")
            return int(cursor.rowcount)

    def count(self) -> int:
        """Return total number of rows in history."""
        with self._db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM downloads").fetchone()
        return int(row["cnt"]) if row else 0

    @staticmethod
    def _row_to_model(row: sqlite3.Row) -> HistoryRecord:
        status_val: DownloadStatus = row["status"]
        return HistoryRecord(
            id=int(row["id"]),
            video_id=str(row["video_id"]),
            title=str(row["title"]),
            output_filename=str(row["output_filename"]),
            download_date=datetime.fromisoformat(str(row["download_date"])),
            file_size=int(row["file_size"]),
            status=status_val,
            selected_format=str(row["selected_format"]),
            url=str(row["url"]),
        )
