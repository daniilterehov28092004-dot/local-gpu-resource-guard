from __future__ import annotations

from pathlib import Path

import pytest

from gpu_guard.config import DEFAULT_CONFIG, load_config, merge_config_overrides
from gpu_guard.domain import Priority
from gpu_guard.errors import ConfigurationError, PolicyConfigurationError


def test_missing_config_uses_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("gpu_guard.config.loader.config_locations", lambda: ())
    result = load_config()
    assert result.source_path is None
    assert result.config == DEFAULT_CONFIG


def test_default_config_is_valid() -> None:
    assert DEFAULT_CONFIG.validation_errors() == ()
    assert DEFAULT_CONFIG.reserved_headroom_mb[Priority.NORMAL] == 3072


def test_explicit_missing_config_is_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        load_config(tmp_path / "missing.toml")


def test_valid_toml_config_is_typed(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """
schema_version = "1"
policy_version = "1"
warning_vram_percent = 75
max_vram_percent = 88
min_free_vram_mb = 1024
poll_interval_seconds = 3
utilization_warning_percent = 92

[priorities.high]
reserved_headroom_mb = 1536
""".strip(),
        encoding="utf-8",
    )
    result = load_config(path)
    assert result.source_path == str(path)
    assert result.config.warning_vram_percent == 75
    assert result.config.max_vram_percent == 88
    assert result.config.reserved_headroom_mb[Priority.HIGH] == 1536
    assert result.config.reserved_headroom_mb[Priority.LOW] == 4096


def test_malformed_toml_is_actionable(tmp_path: Path) -> None:
    path = tmp_path / "bad.toml"
    path.write_text("warning_vram_percent = [", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="Malformed TOML"):
        load_config(path)


def test_invalid_utf8_config_is_actionable(tmp_path: Path) -> None:
    path = tmp_path / "invalid-utf8.toml"
    path.write_bytes(b"warning_vram_percent = \xff")
    with pytest.raises(ConfigurationError, match="UTF-8"):
        load_config(path)


def test_unknown_key_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "unknown.toml"
    path.write_text("not_a_setting = true", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="Unknown configuration key"):
        load_config(path)


def test_invalid_thresholds_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "invalid.toml"
    path.write_text("warning_vram_percent = 99\nmax_vram_percent = 80", encoding="utf-8")
    with pytest.raises(PolicyConfigurationError, match="Invalid policy configuration"):
        load_config(path)


def test_cli_overrides_are_explicit_and_validated() -> None:
    merged = merge_config_overrides(DEFAULT_CONFIG, warning_vram_percent=70.0, min_free_vram_mb=512)
    assert merged.warning_vram_percent == 70.0
    assert merged.min_free_vram_mb == 512
    with pytest.raises(PolicyConfigurationError):
        merge_config_overrides(DEFAULT_CONFIG, max_vram_percent=70.0)
