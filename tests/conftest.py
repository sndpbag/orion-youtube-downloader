"""Shared pytest fixtures for Orion YouTube Downloader tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from orion_downloader.config import AppConfig, ConfigManager
from orion_downloader.database.db import DatabaseManager
from orion_downloader.database.history import HistoryRepository


@pytest.fixture
def isolated_config_manager(tmp_path: Path) -> ConfigManager:
    """Provide a ConfigManager pointing to a temporary JSON path."""
    cfg_path = tmp_path / "config.json"
    mgr = ConfigManager(config_path=cfg_path)
    dl_dir = tmp_path / "downloads"
    mgr.save(AppConfig(download_directory=str(dl_dir)))
    return mgr


@pytest.fixture
def isolated_history_repo(tmp_path: Path) -> HistoryRepository:
    """Provide an isolated SQLite HistoryRepository in tmp_path."""
    db_mgr = DatabaseManager(db_path=tmp_path / "test_history.db")
    return HistoryRepository(db_mgr)
