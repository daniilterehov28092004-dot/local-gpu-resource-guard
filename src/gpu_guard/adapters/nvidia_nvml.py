"""NVIDIA NVML adapter.

This module deliberately contains no policy logic. It translates NVML values
into generic domain models and turns expected driver/runtime conditions into
typed errors. The binding is imported lazily so a machine without the optional
NVIDIA runtime can still use the package and receive a controlled status.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import ModuleType
from typing import Any

from ..domain.enums import GpuVendor, TelemetryState
from ..domain.models import GpuDevice, GpuMemory, GpuProcess, GpuSnapshot, GpuUtilization
from ..errors import (
    AdapterInitializationError,
    AdapterUnavailableError,
    DeviceNotFoundError,
    GpuGuardError,
    GpuPermissionError,
    TelemetryUnavailableError,
)
from .base import AdapterHealth, GpuAdapter

MIB = 1024 * 1024


def _load_nvml() -> ModuleType | None:
    try:
        import pynvml
    except ImportError:
        return None
    return pynvml


def _decode(value: object, fallback: str = "UNKNOWN") -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace").strip() or fallback
    if isinstance(value, str):
        return value.strip() or fallback
    return fallback


def _bytes_to_mb(value: object) -> int | None:
    if value is None:
        return None
    unavailable = getattr(_load_nvml(), "NVML_VALUE_NOT_AVAILABLE", object())
    if value is unavailable:
        return None
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        return None
    return value // MIB


def _error_name(error: BaseException) -> str:
    return type(error).__name__.upper()


def _is_permission_error(error: BaseException) -> bool:
    name = _error_name(error)
    return "NO_PERMISSION" in name or "PERMISSION" in name or "INSUFFICIENT_PERMISSIONS" in name


def _is_unavailable_error(error: BaseException) -> bool:
    name = _error_name(error)
    return any(
        marker in name
        for marker in (
            "LIBRARYNOTFOUND",
            "DRIVERNOTFOUND",
            "DRIVER_NOT_FOUND",
            "UNINITIALIZED",
            "NO_DEVICE",
            "NOT_SUPPORTED",
            "UNKNOWN",
        )
    )


@dataclass(frozen=True, slots=True)
class _ProcessRecord:
    pid: int
    memory_used_mb: int | None


class NvidiaNvmlAdapter(GpuAdapter):
    """Read-only NVIDIA adapter with dependency injection for tests."""

    def __init__(self, nvml_module: ModuleType | Any | None = None) -> None:
        self._nvml = nvml_module if nvml_module is not None else _load_nvml()
        self._initialized = False
        self._device_count: int | None = None

    @property
    def is_initialized(self) -> bool:
        return self._initialized

    def initialize(self) -> None:
        if self._initialized:
            return
        if self._nvml is None:
            raise AdapterUnavailableError(
                "NVIDIA NVML Python binding is unavailable; install the optional NVIDIA dependency."
            )
        try:
            self._nvml.nvmlInit()
        except Exception as exc:
            if _is_permission_error(exc):
                raise GpuPermissionError(
                    "NVIDIA NVML initialization was denied by the driver."
                ) from exc
            if _is_unavailable_error(exc):
                raise AdapterUnavailableError(
                    "NVIDIA NVML or a compatible driver is unavailable on this machine."
                ) from exc
            raise AdapterInitializationError("NVIDIA NVML initialization failed.") from exc
        self._initialized = True
        self._device_count = None

    def shutdown(self) -> None:
        if not self._initialized:
            return
        try:
            self._nvml.nvmlShutdown()
        except Exception:
            # Shutdown is best effort and must not mask the primary result.
            pass
        finally:
            self._initialized = False
            self._device_count = None

    def _ensure_initialized(self) -> None:
        if not self._initialized:
            self.initialize()

    def _count(self) -> int:
        self._ensure_initialized()
        if self._device_count is not None:
            return self._device_count
        try:
            count = self._nvml.nvmlDeviceGetCount()
        except Exception as exc:
            if _is_permission_error(exc):
                raise GpuPermissionError(
                    "NVIDIA device enumeration was denied by the driver."
                ) from exc
            if _is_unavailable_error(exc):
                raise AdapterUnavailableError("NVIDIA GPU enumeration is unavailable.") from exc
            raise TelemetryUnavailableError("NVIDIA device enumeration failed.") from exc
        if not isinstance(count, int) or count < 0:
            raise TelemetryUnavailableError("NVIDIA returned an invalid device count.")
        self._device_count = count
        return count

    def detect_devices(self) -> tuple[GpuDevice, ...]:
        devices: list[GpuDevice] = []
        for index in range(self._count()):
            try:
                handle = self._nvml.nvmlDeviceGetHandleByIndex(index)
                name = _decode(self._nvml.nvmlDeviceGetName(handle), "UNKNOWN_GPU")
                uuid = None
                get_uuid = getattr(self._nvml, "nvmlDeviceGetUUID", None)
                if get_uuid is not None:
                    try:
                        uuid = _decode(get_uuid(handle), "") or None
                    except Exception:
                        uuid = None
            except Exception as exc:
                if _is_permission_error(exc):
                    raise GpuPermissionError(
                        "GPU device metadata was denied by the driver."
                    ) from exc
                raise TelemetryUnavailableError("GPU device metadata could not be read.") from exc
            devices.append(GpuDevice(index=index, name=name, vendor=GpuVendor.NVIDIA, uuid=uuid))
        return tuple(devices)

    def _handle(self, index: int) -> Any:
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or index < 0
            or index >= self._count()
        ):
            raise DeviceNotFoundError(f"GPU index {index} does not exist.")
        try:
            return self._nvml.nvmlDeviceGetHandleByIndex(index)
        except Exception as exc:
            if _is_permission_error(exc):
                raise GpuPermissionError("GPU device access was denied by the driver.") from exc
            raise DeviceNotFoundError(f"GPU index {index} is no longer available.") from exc

    def get_device_snapshot(self, index: int) -> GpuSnapshot:
        handle = self._handle(index)
        devices = self.detect_devices()
        device = devices[index]
        memory, memory_ok = self._memory(handle)
        utilization, utilization_ok = self._utilization(handle)
        temperature = self._temperature(handle)
        processes = self.get_processes(index)
        state = TelemetryState.AVAILABLE if memory_ok and utilization_ok else TelemetryState.PARTIAL
        return GpuSnapshot(
            device=device,
            memory=memory,
            utilization=utilization,
            telemetry_state=state,
            temperature_c=temperature,
            processes=processes,
        )

    def _memory(self, handle: Any) -> tuple[GpuMemory, bool]:
        try:
            info = self._nvml.nvmlDeviceGetMemoryInfo(handle)
            total = _bytes_to_mb(getattr(info, "total", None))
            used = _bytes_to_mb(getattr(info, "used", None))
            free = _bytes_to_mb(getattr(info, "free", None))
            memory = GpuMemory(total_mb=total, used_mb=used, free_mb=free)
            return memory, memory.is_valid
        except Exception as exc:
            if _is_permission_error(exc):
                raise GpuPermissionError("GPU memory telemetry was denied by the driver.") from exc
            return GpuMemory(total_mb=None, used_mb=None, free_mb=None), False

    def _utilization(self, handle: Any) -> tuple[GpuUtilization, bool]:
        try:
            rates = self._nvml.nvmlDeviceGetUtilizationRates(handle)
            percent = getattr(rates, "gpu", None)
            utilization = GpuUtilization(percent=percent)
            return utilization, utilization.is_valid
        except Exception:
            return GpuUtilization(percent=None), False

    def _temperature(self, handle: Any) -> float | None:
        getter = getattr(self._nvml, "nvmlDeviceGetTemperature", None)
        sensor = getattr(self._nvml, "NVML_TEMPERATURE_GPU", 0)
        if getter is None:
            return None
        try:
            value = getter(handle, sensor)
            return float(value) if isinstance(value, (int, float)) else None
        except Exception:
            return None

    def get_processes(self, index: int) -> tuple[GpuProcess, ...]:
        handle = self._handle(index)
        records: dict[int, _ProcessRecord] = {}
        for getter_name in (
            "nvmlDeviceGetComputeRunningProcesses_v3",
            "nvmlDeviceGetComputeRunningProcesses_v2",
            "nvmlDeviceGetComputeRunningProcesses",
            "nvmlDeviceGetGraphicsRunningProcesses_v3",
            "nvmlDeviceGetGraphicsRunningProcesses_v2",
            "nvmlDeviceGetGraphicsRunningProcesses",
        ):
            getter = getattr(self._nvml, getter_name, None)
            if getter is None:
                continue
            try:
                entries = getter(handle)
            except Exception as exc:
                # A process can disappear between enumeration calls. Permission
                # errors are represented as an empty/unknown process set rather
                # than exposing a raw traceback.
                if _is_permission_error(exc) or "NO_PROCESS" in _error_name(exc):
                    continue
                if _is_unavailable_error(exc):
                    continue
                continue
            for entry in entries or ():
                pid = getattr(entry, "pid", None)
                if not isinstance(pid, int) or pid < 0:
                    continue
                memory_mb = _bytes_to_mb(getattr(entry, "usedGpuMemory", None))
                previous = records.get(pid)
                if previous is None or (
                    memory_mb is not None and (previous.memory_used_mb or -1) < memory_mb
                ):
                    records[pid] = _ProcessRecord(pid=pid, memory_used_mb=memory_mb)
        return tuple(
            GpuProcess(
                pid=record.pid,
                name=self._process_name(record.pid),
                gpu_index=index,
                memory_used_mb=record.memory_used_mb,
            )
            for record in sorted(records.values(), key=lambda item: item.pid)
        )

    def _process_name(self, pid: int) -> str | None:
        getter = getattr(self._nvml, "nvmlSystemGetProcessName", None)
        if getter is None:
            return None
        try:
            value = getter(pid, 256)
        except Exception:
            return None
        decoded = _decode(value, "")
        return decoded or None

    def health_check(self) -> AdapterHealth:
        try:
            count = self._count()
        except GpuGuardError as exc:
            return AdapterHealth(
                available=False, message=exc.message, details={"code": str(exc.code)}
            )
        except Exception:
            return AdapterHealth(available=False, message="NVIDIA adapter health check failed.")
        if count == 0:
            return AdapterHealth(
                available=False, message="No NVIDIA GPU was detected.", device_count=0
            )
        return AdapterHealth(
            available=True, message="NVIDIA NVML is available.", device_count=count
        )
