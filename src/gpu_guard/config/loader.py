"""Strict TOML configuration loader with bounded discovery."""

from __future__ import annotations

import os
import sys
import tomllib
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..domain.enums import Priority
from ..domain.models import PolicyConfig
from ..errors import ConfigurationError, PolicyConfigurationError
from .models import DEFAULT_CONFIG, ConfigDocument

CONFIG_FILENAME = "config.toml"


def config_locations() -> tuple[Path, ...]:
    """Return only documented per-user config locations; never scan directories."""

    locations: list[Path] = []
    if sys.platform == "win32":
        app_data = os.environ.get("APPDATA")
        if app_data:
            locations.append(Path(app_data) / "gpu-guard" / CONFIG_FILENAME)
    else:
        xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg_config_home) if xdg_config_home else Path.home() / ".config"
        locations.append(base / "gpu-guard" / CONFIG_FILENAME)
    return tuple(locations)


class ConfigLoadResult(ConfigDocument):
    """Backward-compatible named result for callers that prefer a result type."""


def _number(value: Any, key: str, *, integer: bool = False) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigurationError(f"{key} must be a {'whole number' if integer else 'number'}")
    if integer and not isinstance(value, int):
        raise ConfigurationError(f"{key} must be a whole number")
    return value


def _parse_document(data: Mapping[str, Any]) -> PolicyConfig:
    allowed = {
        "schema_version",
        "policy_version",
        "warning_vram_percent",
        "max_vram_percent",
        "min_free_vram_mb",
        "poll_interval_seconds",
        "utilization_warning_percent",
        "priorities",
    }
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ConfigurationError(f"Unknown configuration key: {unknown[0]}")
    schema_version = data.get("schema_version", "1")
    policy_version = data.get("policy_version", "1")
    if not isinstance(schema_version, str) or not isinstance(policy_version, str):
        raise ConfigurationError("schema_version and policy_version must be strings")
    priorities = data.get("priorities", {})
    if not isinstance(priorities, Mapping):
        raise ConfigurationError("priorities must be a table")
    priority_values = dict(DEFAULT_CONFIG.reserved_headroom_mb)
    for key, value in priorities.items():
        if key not in {priority.value for priority in Priority}:
            raise ConfigurationError(f"Unknown priority: {key}")
        if not isinstance(value, Mapping) or set(value) != {"reserved_headroom_mb"}:
            raise ConfigurationError(f"priorities.{key} must contain reserved_headroom_mb only")
        priority_values[Priority(key)] = int(
            _number(
                value["reserved_headroom_mb"],
                f"priorities.{key}.reserved_headroom_mb",
                integer=True,
            )
        )
    config = PolicyConfig(
        schema_version=schema_version,
        policy_version=policy_version,
        warning_vram_percent=float(
            _number(
                data.get("warning_vram_percent", DEFAULT_CONFIG.warning_vram_percent),
                "warning_vram_percent",
            )
        ),
        max_vram_percent=float(
            _number(
                data.get("max_vram_percent", DEFAULT_CONFIG.max_vram_percent), "max_vram_percent"
            )
        ),
        min_free_vram_mb=int(
            _number(
                data.get("min_free_vram_mb", DEFAULT_CONFIG.min_free_vram_mb),
                "min_free_vram_mb",
                integer=True,
            )
        ),
        poll_interval_seconds=float(
            _number(
                data.get("poll_interval_seconds", DEFAULT_CONFIG.poll_interval_seconds),
                "poll_interval_seconds",
            )
        ),
        utilization_warning_percent=float(
            _number(
                data.get("utilization_warning_percent", DEFAULT_CONFIG.utilization_warning_percent),
                "utilization_warning_percent",
            )
        ),
        reserved_headroom_mb=priority_values,
    )
    errors = config.validation_errors()
    if errors:
        raise PolicyConfigurationError("Invalid policy configuration: " + "; ".join(errors))
    return config


def load_config(path: Path | str | None = None) -> ConfigLoadResult:
    """Load one explicit file or one documented OS config location.

    A missing file is normal and returns defaults. No recursive or wildcard
    search is performed.
    """

    candidate: Path | None
    if path is not None:
        candidate = Path(path)
    else:
        candidate = next((item for item in config_locations() if item.is_file()), None)
    if candidate is None:
        return ConfigLoadResult(config=DEFAULT_CONFIG, source_path=None)
    try:
        with candidate.open("rb") as stream:
            data = tomllib.load(stream)
    except FileNotFoundError:
        if path is None:
            return ConfigLoadResult(config=DEFAULT_CONFIG, source_path=None)
        raise ConfigurationError("Configuration file was not found") from None
    except OSError as exc:
        raise ConfigurationError("Configuration file could not be read") from exc
    except UnicodeError as exc:
        raise ConfigurationError("Configuration file is not valid UTF-8") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError(f"Malformed TOML configuration: {exc}") from exc
    config = _parse_document(data)
    return ConfigLoadResult(config=config, source_path=str(candidate))


def merge_config_overrides(config: PolicyConfig, **overrides: Any) -> PolicyConfig:
    """Apply explicit CLI overrides and validate the resulting document."""

    values = {key: value for key, value in overrides.items() if value is not None}
    if not values:
        return config
    allowed = {
        "warning_vram_percent",
        "max_vram_percent",
        "min_free_vram_mb",
        "poll_interval_seconds",
        "utilization_warning_percent",
    }
    unknown = sorted(set(values) - allowed)
    if unknown:
        raise ConfigurationError(f"Unknown configuration override: {unknown[0]}")
    merged = replace(config, **values)
    errors = merged.validation_errors()
    if errors:
        raise PolicyConfigurationError("Invalid policy configuration: " + "; ".join(errors))
    return merged
