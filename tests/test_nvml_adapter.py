from __future__ import annotations

from types import SimpleNamespace

import pytest

from gpu_guard.adapters import NvidiaNvmlAdapter
from gpu_guard.domain import GpuVendor, TelemetryState
from gpu_guard.errors import (
    AdapterUnavailableError,
    DeviceNotFoundError,
    GpuPermissionError,
)

MIB = 1024 * 1024


class NVMLError_LibraryNotFound(Exception):
    pass


class NVMLError_NoPermission(Exception):
    pass


class NVMLError_NotSupported(Exception):
    pass


class NVMLError_Unknown(Exception):
    pass


class FakeNvml:
    NVML_VALUE_NOT_AVAILABLE = -1
    NVML_TEMPERATURE_GPU = 0

    def __init__(self, *, count: int = 2, init_error: Exception | None = None) -> None:
        self.count = count
        self.init_error = init_error
        self.initialized = False
        self.init_calls = 0
        self.shutdown_calls = 0
        self.unsupported_utilization = False
        self.processes_disappear = False

    def nvmlInit(self) -> None:
        self.init_calls += 1
        if self.init_error:
            raise self.init_error
        self.initialized = True

    def nvmlShutdown(self) -> None:
        self.shutdown_calls += 1
        self.initialized = False

    def nvmlDeviceGetCount(self) -> int:
        return self.count

    def nvmlDeviceGetHandleByIndex(self, index: int) -> int:
        if index >= self.count:
            raise NVMLError_Unknown("gone")
        return index

    def nvmlDeviceGetName(self, handle: int) -> bytes:
        return f"Fake GPU {handle}".encode()

    def nvmlDeviceGetUUID(self, handle: int) -> bytes:
        return f"GPU-{handle}".encode()

    def nvmlDeviceGetMemoryInfo(self, handle: int) -> SimpleNamespace:
        total = (8_192 + handle * 1_024) * MIB
        used = (2_048 + handle * 512) * MIB
        return SimpleNamespace(total=total, used=used, free=total - used)

    def nvmlDeviceGetUtilizationRates(self, _handle: int) -> SimpleNamespace:
        if self.unsupported_utilization:
            raise NVMLError_NotSupported("unsupported")
        return SimpleNamespace(gpu=42)

    def nvmlDeviceGetTemperature(self, _handle: int, _sensor: int) -> int:
        return 55

    def nvmlDeviceGetComputeRunningProcesses_v3(self, handle: int) -> list[SimpleNamespace]:
        if self.processes_disappear:
            raise NVMLError_Unknown("process disappeared")
        return [SimpleNamespace(pid=200 + handle, usedGpuMemory=512 * MIB)]

    def nvmlDeviceGetGraphicsRunningProcesses_v3(self, handle: int) -> list[SimpleNamespace]:
        if self.processes_disappear:
            raise NVMLError_Unknown("process disappeared")
        return [
            SimpleNamespace(pid=200 + handle, usedGpuMemory=768 * MIB),
            SimpleNamespace(pid=300 + handle, usedGpuMemory=self.NVML_VALUE_NOT_AVAILABLE),
        ]

    def nvmlSystemGetProcessName(self, pid: int, _length: int) -> bytes:
        return f"worker-{pid}.exe".encode()


def test_no_gpu_is_controlled() -> None:
    adapter = NvidiaNvmlAdapter(FakeNvml(count=0))
    assert adapter.detect_devices() == ()
    health = adapter.health_check()
    assert health.available is False
    assert health.device_count == 0
    adapter.shutdown()


def test_single_and_multiple_gpu_detection() -> None:
    adapter = NvidiaNvmlAdapter(FakeNvml(count=2))
    devices = adapter.detect_devices()
    assert [device.index for device in devices] == [0, 1]
    assert all(device.vendor is GpuVendor.NVIDIA for device in devices)
    assert devices[1].uuid == "GPU-1"
    adapter.shutdown()


def test_snapshot_normalizes_memory_utilization_and_temperature() -> None:
    adapter = NvidiaNvmlAdapter(FakeNvml(count=1))
    snapshot = adapter.get_device_snapshot(0)
    assert snapshot.memory.total_mb == 8192
    assert snapshot.memory.used_mb == 2048
    assert snapshot.memory.free_mb == 6144
    assert snapshot.utilization.percent == 42
    assert snapshot.temperature_c == 55.0
    assert snapshot.telemetry_state is TelemetryState.AVAILABLE
    adapter.shutdown()


def test_processes_are_minimal_sorted_and_deduplicated() -> None:
    adapter = NvidiaNvmlAdapter(FakeNvml(count=1))
    processes = adapter.get_processes(0)
    assert [process.pid for process in processes] == [200, 300]
    assert processes[0].name == "worker-200.exe"
    assert processes[0].memory_used_mb == 768
    assert processes[1].memory_used_mb is None
    assert processes[0].gpu_index == 0
    adapter.shutdown()


def test_process_exit_race_is_controlled() -> None:
    fake = FakeNvml(count=1)
    fake.processes_disappear = True
    adapter = NvidiaNvmlAdapter(fake)
    assert adapter.get_processes(0) == ()
    adapter.shutdown()


def test_unsupported_metric_marks_snapshot_partial() -> None:
    fake = FakeNvml(count=1)
    fake.unsupported_utilization = True
    adapter = NvidiaNvmlAdapter(fake)
    snapshot = adapter.get_device_snapshot(0)
    assert snapshot.telemetry_state is TelemetryState.PARTIAL
    assert snapshot.utilization.percent is None
    adapter.shutdown()


def test_missing_binding_is_controlled() -> None:
    adapter = NvidiaNvmlAdapter(None)
    adapter._nvml = None
    with pytest.raises(AdapterUnavailableError):
        adapter.initialize()


def test_driver_missing_is_controlled() -> None:
    adapter = NvidiaNvmlAdapter(FakeNvml(init_error=NVMLError_LibraryNotFound()))
    with pytest.raises(AdapterUnavailableError):
        adapter.initialize()


def test_permission_error_is_typed() -> None:
    adapter = NvidiaNvmlAdapter(FakeNvml(init_error=NVMLError_NoPermission()))
    with pytest.raises(GpuPermissionError):
        adapter.initialize()


def test_invalid_gpu_index_is_typed() -> None:
    adapter = NvidiaNvmlAdapter(FakeNvml(count=1))
    with pytest.raises(DeviceNotFoundError):
        adapter.get_device_snapshot(1)
    adapter.shutdown()


def test_lifecycle_is_idempotent_and_context_managed() -> None:
    fake = FakeNvml(count=1)
    adapter = NvidiaNvmlAdapter(fake)
    with adapter as active:
        assert active is adapter
        adapter.initialize()
    adapter.shutdown()
    assert fake.init_calls == 1
    assert fake.shutdown_calls == 1
