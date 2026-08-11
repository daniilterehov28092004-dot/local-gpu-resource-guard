"""Typed, user-facing error taxonomy.

The CLI maps these stable codes to documented exit codes. Error messages are
kept free of command lines, environment variables, and private filesystem
details.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any


class ErrorCode(StrEnum):
    """Stable machine-readable error identifiers."""

    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    POLICY_CONFIGURATION_ERROR = "POLICY_CONFIGURATION_ERROR"
    ADAPTER_UNAVAILABLE = "ADAPTER_UNAVAILABLE"
    ADAPTER_INITIALIZATION_ERROR = "ADAPTER_INITIALIZATION_ERROR"
    UNSUPPORTED_GPU = "UNSUPPORTED_GPU"
    TELEMETRY_UNAVAILABLE = "TELEMETRY_UNAVAILABLE"
    INVALID_TELEMETRY = "INVALID_TELEMETRY"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    DEVICE_NOT_FOUND = "DEVICE_NOT_FOUND"
    INVALID_REQUEST = "INVALID_REQUEST"
    SERIALIZATION_ERROR = "SERIALIZATION_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class GpuGuardError(Exception):
    """Base error with a stable code and safe public message."""

    code = ErrorCode.INTERNAL_ERROR

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ConfigurationError(GpuGuardError):
    code = ErrorCode.CONFIGURATION_ERROR


class PolicyConfigurationError(ConfigurationError):
    code = ErrorCode.POLICY_CONFIGURATION_ERROR


class AdapterError(GpuGuardError):
    code = ErrorCode.ADAPTER_UNAVAILABLE


class AdapterUnavailableError(AdapterError):
    code = ErrorCode.ADAPTER_UNAVAILABLE


class AdapterInitializationError(AdapterError):
    code = ErrorCode.ADAPTER_INITIALIZATION_ERROR


class UnsupportedGpuError(AdapterError):
    code = ErrorCode.UNSUPPORTED_GPU


class TelemetryUnavailableError(AdapterError):
    code = ErrorCode.TELEMETRY_UNAVAILABLE


class InvalidTelemetryError(AdapterError):
    code = ErrorCode.INVALID_TELEMETRY


class GpuPermissionError(AdapterError):
    code = ErrorCode.PERMISSION_DENIED


class DeviceNotFoundError(AdapterError):
    code = ErrorCode.DEVICE_NOT_FOUND


class InvalidRequestError(GpuGuardError):
    code = ErrorCode.INVALID_REQUEST


class SerializationError(GpuGuardError):
    code = ErrorCode.SERIALIZATION_ERROR
