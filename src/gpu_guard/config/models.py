"""Configuration document models."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.models import PolicyConfig

DEFAULT_CONFIG = PolicyConfig()


@dataclass(frozen=True, slots=True)
class ConfigDocument:
    """Resolved configuration plus its documented source."""

    config: PolicyConfig
    source_path: str | None = None
