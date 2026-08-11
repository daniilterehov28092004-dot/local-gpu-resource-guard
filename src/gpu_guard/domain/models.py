"""Typed hardware-independent models.

Models intentionally preserve uncertain telemetry instead of inventing values.
Validation is exposed as deterministic predicates so a policy evaluation can
return a controlled decision rather than leaking a traceback.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .enums import DecisionResult, GpuVendor, Priority, ReasonCode, TelemetryState


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True, slots=True)
class GpuDevice:
    index: int
    name: str
    vendor: GpuVendor = GpuVendor.NVIDIA
    uuid: str | None = None

    @property
    def is_valid(self) -> bool:
        return _is_int(self.index) and self.index >= 0 and bool(self.name.strip())


@dataclass(frozen=True, slots=True)
class GpuMemory:
    total_mb: int | None
    used_mb: int | None
    free_mb: int | None

    @property
    def is_valid(self) -> bool:
        values = (self.total_mb, self.used_mb, self.free_mb)
        if not all(_is_int(value) for value in values):
            return False
        assert self.total_mb is not None
        assert self.used_mb is not None
        assert self.free_mb is not None
        return (
            self.total_mb > 0
            and self.used_mb >= 0
            and self.free_mb >= 0
            and self.used_mb <= self.total_mb
            and self.free_mb <= self.total_mb
            and self.used_mb + self.free_mb <= self.total_mb
        )


@dataclass(frozen=True, slots=True)
class GpuUtilization:
    percent: float | None

    @property
    def is_valid(self) -> bool:
        return (
            self.percent is not None
            and isinstance(self.percent, (int, float))
            and not isinstance(self.percent, bool)
            and math.isfinite(float(self.percent))
            and 0.0 <= float(self.percent) <= 100.0
        )


@dataclass(frozen=True, slots=True)
class GpuProcess:
    pid: int
    name: str | None
    gpu_index: int
    memory_used_mb: int | None = None

    @property
    def safe_name(self) -> str:
        """Return a bounded display name without collecting command metadata."""

        if not self.name or not self.name.strip():
            return "UNKNOWN_NAME"
        return self.name.strip()[:256]

    @property
    def is_valid(self) -> bool:
        return (
            _is_int(self.pid)
            and self.pid >= 0
            and _is_int(self.gpu_index)
            and self.gpu_index >= 0
            and (
                self.memory_used_mb is None
                or (_is_int(self.memory_used_mb) and self.memory_used_mb >= 0)
            )
        )


@dataclass(frozen=True, slots=True)
class GpuSnapshot:
    device: GpuDevice
    memory: GpuMemory
    utilization: GpuUtilization
    telemetry_state: TelemetryState = TelemetryState.AVAILABLE
    temperature_c: float | None = None
    processes: tuple[GpuProcess, ...] = ()

    @property
    def is_valid(self) -> bool:
        return (
            self.device.is_valid
            and self.memory.is_valid
            and self.utilization.is_valid
            and all(process.is_valid for process in self.processes)
        )


def _default_reserved_headroom() -> Mapping[Priority, int]:
    return MappingProxyType(
        {
            Priority.LOW: 4096,
            Priority.NORMAL: 3072,
            Priority.HIGH: 2048,
            Priority.CRITICAL: 1024,
        }
    )


@dataclass(frozen=True, slots=True)
class PolicyConfig:
    schema_version: str = "1"
    policy_version: str = "1"
    warning_vram_percent: float = 80.0
    max_vram_percent: float = 90.0
    min_free_vram_mb: int = 2048
    poll_interval_seconds: float = 2.0
    utilization_warning_percent: float = 95.0
    reserved_headroom_mb: Mapping[Priority, int] = field(default_factory=_default_reserved_headroom)

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "reserved_headroom_mb", MappingProxyType(dict(self.reserved_headroom_mb))
        )

    def validation_errors(self) -> tuple[str, ...]:
        errors: list[str] = []
        if self.schema_version != "1":
            errors.append("schema_version must be '1'")
        if self.policy_version != "1":
            errors.append("policy_version must be '1'")
        if not isinstance(self.warning_vram_percent, (int, float)) or isinstance(
            self.warning_vram_percent, bool
        ):
            errors.append("warning_vram_percent must be a number")
        elif (
            not math.isfinite(float(self.warning_vram_percent))
            or not 0 < float(self.warning_vram_percent) < 100
        ):
            errors.append("warning_vram_percent must be finite and between 0 and 100")
        if not isinstance(self.max_vram_percent, (int, float)) or isinstance(
            self.max_vram_percent, bool
        ):
            errors.append("max_vram_percent must be a number")
        elif (
            not math.isfinite(float(self.max_vram_percent))
            or not 0 < float(self.max_vram_percent) <= 100
        ):
            errors.append("max_vram_percent must be finite and between 0 and 100")
        if (
            isinstance(self.warning_vram_percent, (int, float))
            and isinstance(self.max_vram_percent, (int, float))
            and float(self.max_vram_percent) <= float(self.warning_vram_percent)
        ):
            errors.append("max_vram_percent must be greater than warning_vram_percent")
        if not _is_int(self.min_free_vram_mb) or self.min_free_vram_mb < 0:
            errors.append("min_free_vram_mb must be a non-negative integer")
        if (
            not isinstance(self.poll_interval_seconds, (int, float))
            or isinstance(self.poll_interval_seconds, bool)
            or not math.isfinite(float(self.poll_interval_seconds))
            or not 0.1 <= float(self.poll_interval_seconds) <= 3600
        ):
            errors.append("poll_interval_seconds must be finite and between 0.1 and 3600 seconds")
        if (
            not isinstance(self.utilization_warning_percent, (int, float))
            or isinstance(self.utilization_warning_percent, bool)
            or not math.isfinite(float(self.utilization_warning_percent))
            or not 0 <= float(self.utilization_warning_percent) <= 100
        ):
            errors.append("utilization_warning_percent must be between 0 and 100")
        for priority in Priority:
            value = self.reserved_headroom_mb.get(priority)
            if not _is_int(value) or value < 0:
                errors.append(
                    f"reserved_headroom_mb.{priority.value} must be a non-negative integer"
                )
        return tuple(errors)


@dataclass(frozen=True, slots=True)
class WorkloadRequest:
    requested_vram_mb: int
    priority: Priority = Priority.NORMAL
    label: str | None = None


@dataclass(frozen=True, slots=True)
class PolicyThresholds:
    warning_vram_percent: float
    max_vram_percent: float
    min_free_vram_mb: int
    reserved_headroom_mb: int
    utilization_warning_percent: float


@dataclass(frozen=True, slots=True)
class PolicyMeasurements:
    total_vram_mb: int | None
    used_vram_mb: int | None
    free_vram_mb: int | None
    memory_utilization_percent: float | None
    gpu_utilization_percent: float | None
    safe_headroom_mb: int | None
    free_after_request_mb: int | None


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    result: DecisionResult
    reason_code: ReasonCode
    explanation: str
    measurements: PolicyMeasurements
    thresholds: PolicyThresholds
    requested_workload: WorkloadRequest
    policy_version: str

    @property
    def is_terminal_success(self) -> bool:
        return self.result is DecisionResult.ALLOW
