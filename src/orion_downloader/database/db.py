"""SQLite database initialization and connection management."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from orion_downloader.constants import HISTORY_DB_NAME, get_app_data_dir
from orion_downloader.core.exceptions import DatabaseError

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT NOT NULL,
    title TEXT NOT NULL,
    output_filename TEXT NOT NULL,
    download_date TEXT NOT NULL,
    file_size INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    selected_format TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_downloads_video_id ON downloads (video_id);
CREATE INDEX IF NOT EXISTS idx_downloads_date ON downloads (download_date DESC);
"""


class DatabaseManager:
    """Manages SQLite connections and schema migrations."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path or (get_app_data_dir() / HISTORY_DB_NAME)

    @property
    def db_path(self) -> Path:
        """Return the SQLite database file path."""
        return self._db_path

    def initialize(self) -> None:
        """Create database directory, file, and schema if missing."""
        try:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            with self.connection() as conn:
                conn.executescript(_SCHEMA_SQL)
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to initialize SQLite database: {exc}") from exc

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a configured SQLite connection inside a transaction."""
        try:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self._db_path)
            conn.row_factory = sqlite3.Row
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not connect to database '{self._db_path}': {exc}") from exc

        try:
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise DatabaseError(f"Database transaction failed: {exc}") from exc
        finally:
            conn.close()
