"""Stable domain enums used by policy and serialization contracts."""

from enum import StrEnum


class GpuVendor(StrEnum):
    NVIDIA = "nvidia"
    AMD = "amd"
    INTEL = "intel"
    UNKNOWN = "unknown"


class TelemetryState(StrEnum):
    AVAILABLE = "available"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"


class Priority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class DecisionResult(StrEnum):
    ALLOW = "ALLOW"
    WARN = "WARN"
    DENY = "DENY"
    UNKNOWN = "UNKNOWN"


class ReasonCode(StrEnum):
    """Public reason codes; additions are backward-compatible, renames are not."""

    SUFFICIENT_HEADROOM = "SUFFICIENT_HEADROOM"
    VRAM_WARNING_THRESHOLD = "VRAM_WARNING_THRESHOLD"
    VRAM_HARD_LIMIT = "VRAM_HARD_LIMIT"
    INSUFFICIENT_REQUESTED_HEADROOM = "INSUFFICIENT_REQUESTED_HEADROOM"
    HIGH_GPU_UTILIZATION = "HIGH_GPU_UTILIZATION"
    TELEMETRY_UNAVAILABLE = "TELEMETRY_UNAVAILABLE"
    UNSUPPORTED_GPU = "UNSUPPORTED_GPU"
    DEVICE_NOT_FOUND = "DEVICE_NOT_FOUND"
    INVALID_REQUEST = "INVALID_REQUEST"
    INVALID_TELEMETRY = "INVALID_TELEMETRY"
    POLICY_CONFIGURATION_ERROR = "POLICY_CONFIGURATION_ERROR"
    NO_GPU = "NO_GPU"
    ADAPTER_UNAVAILABLE = "ADAPTER_UNAVAILABLE"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    PROCESS_UNAVAILABLE = "PROCESS_UNAVAILABLE"
