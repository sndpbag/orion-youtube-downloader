"""Unit tests for configuration loading, validation, updating, and resetting."""

from __future__ import annotations

from pathlib import Path

import pytest

from orion_downloader.config import AppConfig, ConfigManager
from orion_downloader.core.exceptions import ConfigError


def test_config_load_defaults_and_save(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    mgr = ConfigManager(config_path=cfg_path)

    default_cfg = mgr.load()
    assert default_cfg.default_container == "mp4"
    assert default_cfg.audio_bitrate == "192k"

    updated = mgr.set_value("audio_bitrate", "320k")
    assert updated.audio_bitrate == "320k"
    assert cfg_path.exists()

    reloaded = mgr.load()
    assert reloaded.audio_bitrate == "320k"


def test_config_boolean_and_int_coercion(tmp_path: Path) -> None:
    mgr = ConfigManager(config_path=tmp_path / "config.json")
    mgr.save(AppConfig())

    cfg = mgr.set_value("show_progress", "false")
    assert cfg.show_progress is False

    cfg = mgr.set_value("max_retries", "5")
    assert cfg.max_retries == 5

    reset_cfg = mgr.reset()
    assert reset_cfg.show_progress is True
    assert reset_cfg.max_retries == 3


def test_config_rejects_invalid_keys_and_values(tmp_path: Path) -> None:
    mgr = ConfigManager(config_path=tmp_path / "config.json")
    with pytest.raises(ConfigError):
        mgr.set_value("nonexistent_key", "val")
    with pytest.raises(ConfigError):
        mgr.set_value("default_container", "mkv")
    with pytest.raises(ConfigError):
        mgr.set_value("show_progress", "maybe")
