"""Application configuration model and JSON persistence manager."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator
from pydantic import ValidationError as PydanticValidationError

from orion_downloader.constants import (
    CONFIG_FILE_NAME,
    SUPPORTED_AUDIO_BITRATES,
    SUPPORTED_AUDIO_FORMATS,
    SUPPORTED_VIDEO_CONTAINERS,
    get_app_data_dir,
)
from orion_downloader.core.exceptions import ConfigError


class AppConfig(BaseModel):
    """Persistent user configuration for Orion YouTube Downloader."""

    download_directory: str = "~/Downloads/Orion"
    default_format: str = "best"
    default_container: str = "mp4"
    audio_format: str = "mp3"
    audio_bitrate: str = "192k"
    max_retries: int = Field(default=3, ge=0, le=20)
    concurrent_downloads: int = Field(default=2, ge=1, le=8)
    show_progress: bool = True

    @field_validator("default_container")
    @classmethod
    def _validate_container(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_VIDEO_CONTAINERS:
            allowed = ", ".join(SUPPORTED_VIDEO_CONTAINERS)
            raise ValueError(f"default_container must be one of: {allowed}")
        return normalized

    @field_validator("audio_format")
    @classmethod
    def _validate_audio_format(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_AUDIO_FORMATS:
            allowed = ", ".join(SUPPORTED_AUDIO_FORMATS)
            raise ValueError(f"audio_format must be one of: {allowed}")
        return normalized

    @field_validator("audio_bitrate")
    @classmethod
    def _validate_audio_bitrate(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_AUDIO_BITRATES:
            allowed = ", ".join(SUPPORTED_AUDIO_BITRATES)
            raise ValueError(f"audio_bitrate must be one of: {allowed}")
        return normalized

    @field_validator("download_directory")
    @classmethod
    def _validate_download_dir(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("download_directory cannot be empty")
        return cleaned

    def resolved_download_directory(self) -> Path:
        """Return the expanded Path for download_directory."""
        return Path(self.download_directory).expanduser().resolve()


class ConfigManager:
    """Loads, validates, updates, and persists AppConfig to JSON."""

    def __init__(self, config_path: Path | None = None) -> None:
        self._config_path = config_path or (get_app_data_dir() / CONFIG_FILE_NAME)

    @property
    def config_path(self) -> Path:
        """Return the path to the JSON configuration file."""
        return self._config_path

    def load(self) -> AppConfig:
        """Load configuration from disk, returning defaults if file does not exist."""
        if not self._config_path.exists():
            return AppConfig()
        try:
            raw_text = self._config_path.read_text(encoding="utf-8")
            data = json.loads(raw_text)
            if not isinstance(data, dict):
                raise ConfigError(
                    f"Configuration file {self._config_path} must contain a JSON object.",
                    suggestion="Run 'orion-dl config reset' to restore defaults.",
                )
            return AppConfig.model_validate(data)
        except json.JSONDecodeError as exc:
            raise ConfigError(
                f"Invalid JSON in configuration file {self._config_path}: {exc}",
                suggestion="Run 'orion-dl config reset' to restore defaults.",
            ) from exc
        except PydanticValidationError as exc:
            raise ConfigError(
                f"Invalid configuration values in {self._config_path}: {exc}",
                suggestion="Run 'orion-dl config reset' to restore defaults.",
            ) from exc
        except OSError as exc:
            raise ConfigError(f"Could not read config file {self._config_path}: {exc}") from exc

    def save(self, config: AppConfig) -> Path:
        """Persist configuration atomically to disk."""
        try:
            self._config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self._config_path.with_suffix(".json.tmp")
            payload = json.dumps(config.model_dump(), indent=2) + "\n"
            tmp_path.write_text(payload, encoding="utf-8")
            tmp_path.replace(self._config_path)
            return self._config_path
        except OSError as exc:
            raise ConfigError(f"Could not save config file {self._config_path}: {exc}") from exc

    def set_value(self, key: str, raw_value: str) -> AppConfig:
        """Validate and update a single configuration key from a CLI string value."""
        valid_fields = AppConfig.model_fields
        if key not in valid_fields:
            allowed = ", ".join(sorted(valid_fields.keys()))
            raise ConfigError(
                f"Unknown configuration key '{key}'.",
                suggestion=f"Valid keys are: {allowed}",
            )

        current = self.load()
        data = current.model_dump()
        parsed_value = self._coerce_cli_value(key, raw_value, data[key])
        data[key] = parsed_value

        try:
            updated = AppConfig.model_validate(data)
        except PydanticValidationError as exc:
            raise ConfigError(f"Invalid value for '{key}': {exc}") from exc

        self.save(updated)
        return updated

    def reset(self) -> AppConfig:
        """Reset configuration to factory defaults and persist."""
        default_config = AppConfig()
        self.save(default_config)
        return default_config

    @staticmethod
    def _coerce_cli_value(key: str, raw_value: str, existing_value: Any) -> Any:
        if isinstance(existing_value, bool):
            lowered = raw_value.strip().lower()
            if lowered in {"true", "1", "yes", "on"}:
                return True
            if lowered in {"false", "0", "no", "off"}:
                return False
            raise ConfigError(
                f"Invalid boolean '{raw_value}' for '{key}'. Use true or false."
            )
        if isinstance(existing_value, int):
            try:
                return int(raw_value.strip())
            except ValueError as exc:
                raise ConfigError(f"Invalid integer '{raw_value}' for '{key}'.") from exc
        return raw_value.strip()
