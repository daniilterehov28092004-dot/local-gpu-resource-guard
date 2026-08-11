"""Generic adapter protocol and health result."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from ..domain.models import GpuDevice, GpuProcess, GpuSnapshot


@dataclass(frozen=True, slots=True)
class AdapterHealth:
    available: bool
    message: str
    device_count: int = 0
    details: dict[str, str] = field(default_factory=dict)


class GpuAdapter(ABC):
    """Minimal interface consumed by services and the CLI."""

    @abstractmethod
    def initialize(self) -> None:
        """Initialize the vendor runtime."""

    @abstractmethod
    def shutdown(self) -> None:
        """Release the vendor runtime; must be safe to call repeatedly."""

    @abstractmethod
    def detect_devices(self) -> tuple[GpuDevice, ...]:
        """Return normalized devices in stable index order."""

    @abstractmethod
    def get_device_snapshot(self, index: int) -> GpuSnapshot:
        """Read one normalized device snapshot."""

    @abstractmethod
    def get_processes(self, index: int) -> tuple[GpuProcess, ...]:
        """Read minimal GPU process metadata for one device."""

    @abstractmethod
    def health_check(self) -> AdapterHealth:
        """Return a controlled availability result."""

    def __enter__(self) -> GpuAdapter:
        self.initialize()
        return self

    def __exit__(self, _exc_type: object, _exc: object, _tb: object) -> None:
        self.shutdown()
