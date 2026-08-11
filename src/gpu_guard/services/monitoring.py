"""Adapter orchestration without policy or presentation concerns."""

from __future__ import annotations

from dataclasses import dataclass

from ..adapters.base import GpuAdapter
from ..domain.enums import DecisionResult, ReasonCode
from ..domain.models import (
    GpuDevice,
    GpuProcess,
    GpuSnapshot,
    PolicyConfig,
    PolicyDecision,
    PolicyMeasurements,
    PolicyThresholds,
    WorkloadRequest,
)
from ..domain.policy import POLICY_VERSION
from ..errors import DeviceNotFoundError


@dataclass(frozen=True, slots=True)
class MonitoringSnapshot:
    device: GpuDevice
    snapshot: GpuSnapshot


class MonitoringService:
    """Collect normalized snapshots and minimal process metadata."""

    def __init__(self, adapter: GpuAdapter) -> None:
        self.adapter = adapter

    def devices(self) -> tuple[GpuDevice, ...]:
        return self.adapter.detect_devices()

    def snapshots(self, gpu_index: int | None = None) -> tuple[GpuSnapshot, ...]:
        devices = self.devices()
        selected = self._select_devices(devices, gpu_index)
        return tuple(self.adapter.get_device_snapshot(device.index) for device in selected)

    def processes(self, gpu_index: int | None = None) -> tuple[GpuProcess, ...]:
        devices = self.devices()
        selected = self._select_devices(devices, gpu_index)
        result: list[GpuProcess] = []
        for device in selected:
            result.extend(self.adapter.get_processes(device.index))
        return tuple(result)

    @staticmethod
    def _select_devices(
        devices: tuple[GpuDevice, ...], gpu_index: int | None
    ) -> tuple[GpuDevice, ...]:
        if not devices:
            return ()
        if gpu_index is None:
            return devices
        for device in devices:
            if device.index == gpu_index:
                return (device,)
        raise DeviceNotFoundError(f"GPU index {gpu_index} does not exist.")


def no_gpu_decision(config: PolicyConfig, request: WorkloadRequest) -> PolicyDecision:
    """Return a valid, fail-safe decision when no GPU is discoverable."""

    reserved = config.reserved_headroom_mb.get(request.priority, 0)
    return PolicyDecision(
        result=DecisionResult.UNKNOWN,
        reason_code=ReasonCode.NO_GPU,
        explanation="No supported NVIDIA GPU was detected; the workload was not assumed safe.",
        measurements=PolicyMeasurements(
            total_vram_mb=None,
            used_vram_mb=None,
            free_vram_mb=None,
            memory_utilization_percent=None,
            gpu_utilization_percent=None,
            safe_headroom_mb=None,
            free_after_request_mb=None,
        ),
        thresholds=PolicyThresholds(
            warning_vram_percent=float(config.warning_vram_percent),
            max_vram_percent=float(config.max_vram_percent),
            min_free_vram_mb=config.min_free_vram_mb,
            reserved_headroom_mb=reserved,
            utilization_warning_percent=float(config.utilization_warning_percent),
        ),
        requested_workload=request,
        policy_version=POLICY_VERSION,
    )
