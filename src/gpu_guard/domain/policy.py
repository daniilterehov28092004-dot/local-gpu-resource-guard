"""Deterministic, hardware-independent policy evaluation."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Final

from .enums import DecisionResult, GpuVendor, Priority, ReasonCode, TelemetryState
from .models import (
    GpuSnapshot,
    PolicyConfig,
    PolicyDecision,
    PolicyMeasurements,
    PolicyThresholds,
    WorkloadRequest,
)

POLICY_VERSION: Final[str] = "1"


def _decimal(value: object) -> Decimal | None:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return result if result.is_finite() else None


class PolicyEngine:
    """Evaluate a snapshot without I/O, mutation, or vendor-specific logic."""

    def __init__(self, config: PolicyConfig | None = None) -> None:
        self.config = config or PolicyConfig()

    def evaluate(self, snapshot: GpuSnapshot, request: WorkloadRequest) -> PolicyDecision:
        config = self.config
        request_is_valid = self._valid_request(request)
        priority = request.priority if request_is_valid else Priority.NORMAL
        reserved = config.reserved_headroom_mb.get(priority, 0)
        thresholds = PolicyThresholds(
            warning_vram_percent=float(config.warning_vram_percent),
            max_vram_percent=float(config.max_vram_percent),
            min_free_vram_mb=config.min_free_vram_mb,
            reserved_headroom_mb=reserved,
            utilization_warning_percent=float(config.utilization_warning_percent),
        )
        measurements = PolicyMeasurements(
            total_vram_mb=snapshot.memory.total_mb,
            used_vram_mb=snapshot.memory.used_mb,
            free_vram_mb=snapshot.memory.free_mb,
            memory_utilization_percent=None,
            gpu_utilization_percent=snapshot.utilization.percent,
            safe_headroom_mb=None,
            free_after_request_mb=None,
        )
        if config.validation_errors():
            return self._decision(
                DecisionResult.UNKNOWN,
                ReasonCode.POLICY_CONFIGURATION_ERROR,
                "Policy configuration is invalid; no workload may be assumed safe.",
                measurements,
                thresholds,
                request,
            )
        if not request_is_valid:
            return self._decision(
                DecisionResult.DENY,
                ReasonCode.INVALID_REQUEST,
                "The requested VRAM and priority must be valid non-negative values.",
                measurements,
                thresholds,
                request,
            )
        if snapshot.device.vendor is not GpuVendor.NVIDIA:
            return self._decision(
                DecisionResult.UNKNOWN,
                ReasonCode.UNSUPPORTED_GPU,
                "This release has no implemented policy telemetry adapter for the selected "
                "GPU vendor.",
                measurements,
                thresholds,
                request,
            )
        if snapshot.telemetry_state is not TelemetryState.AVAILABLE:
            return self._decision(
                DecisionResult.UNKNOWN,
                ReasonCode.TELEMETRY_UNAVAILABLE,
                "Complete GPU telemetry is unavailable; the workload was not assumed safe.",
                measurements,
                thresholds,
                request,
            )
        if not snapshot.is_valid:
            return self._decision(
                DecisionResult.UNKNOWN,
                ReasonCode.INVALID_TELEMETRY,
                "GPU telemetry is missing or internally inconsistent.",
                measurements,
                thresholds,
                request,
            )

        assert snapshot.memory.total_mb is not None
        assert snapshot.memory.used_mb is not None
        assert snapshot.memory.free_mb is not None
        memory_percent_decimal = (
            Decimal(snapshot.memory.used_mb) * Decimal(100) / Decimal(snapshot.memory.total_mb)
        )
        memory_percent = float(memory_percent_decimal)
        safe_headroom = max(config.min_free_vram_mb, reserved)
        free_after_request = snapshot.memory.free_mb - request.requested_vram_mb
        measurements = PolicyMeasurements(
            total_vram_mb=snapshot.memory.total_mb,
            used_vram_mb=snapshot.memory.used_mb,
            free_vram_mb=snapshot.memory.free_mb,
            memory_utilization_percent=memory_percent,
            gpu_utilization_percent=snapshot.utilization.percent,
            safe_headroom_mb=safe_headroom,
            free_after_request_mb=free_after_request,
        )
        warning_percent = _decimal(config.warning_vram_percent)
        hard_percent = _decimal(config.max_vram_percent)
        utilization_warning = _decimal(config.utilization_warning_percent)
        gpu_utilization = _decimal(snapshot.utilization.percent)
        if hard_percent is None or warning_percent is None or utilization_warning is None:
            return self._decision(
                DecisionResult.UNKNOWN,
                ReasonCode.POLICY_CONFIGURATION_ERROR,
                "Policy thresholds are not finite numbers.",
                measurements,
                thresholds,
                request,
            )
        if memory_percent_decimal >= hard_percent:
            return self._decision(
                DecisionResult.DENY,
                ReasonCode.VRAM_HARD_LIMIT,
                "Current VRAM usage is at or above the configured hard limit.",
                measurements,
                thresholds,
                request,
            )
        if free_after_request < safe_headroom:
            return self._decision(
                DecisionResult.DENY,
                ReasonCode.INSUFFICIENT_REQUESTED_HEADROOM,
                "The requested workload would consume the configured safety headroom.",
                measurements,
                thresholds,
                request,
            )
        if memory_percent_decimal >= warning_percent:
            return self._decision(
                DecisionResult.WARN,
                ReasonCode.VRAM_WARNING_THRESHOLD,
                "The workload fits, but current VRAM usage is at or above the warning threshold.",
                measurements,
                thresholds,
                request,
            )
        if gpu_utilization is not None and gpu_utilization >= utilization_warning:
            return self._decision(
                DecisionResult.WARN,
                ReasonCode.HIGH_GPU_UTILIZATION,
                "The workload fits, but current GPU utilization is high.",
                measurements,
                thresholds,
                request,
            )
        return self._decision(
            DecisionResult.ALLOW,
            ReasonCode.SUFFICIENT_HEADROOM,
            "Requested VRAM fits while preserving the configured safety headroom.",
            measurements,
            thresholds,
            request,
        )

    @staticmethod
    def _valid_request(request: WorkloadRequest) -> bool:
        return (
            isinstance(request, WorkloadRequest)
            and isinstance(request.requested_vram_mb, int)
            and not isinstance(request.requested_vram_mb, bool)
            and request.requested_vram_mb >= 0
            and isinstance(request.priority, Priority)
        )

    @staticmethod
    def _decision(
        result: DecisionResult,
        reason: ReasonCode,
        explanation: str,
        measurements: PolicyMeasurements,
        thresholds: PolicyThresholds,
        request: WorkloadRequest,
    ) -> PolicyDecision:
        return PolicyDecision(
            result=result,
            reason_code=reason,
            explanation=explanation,
            measurements=measurements,
            thresholds=thresholds,
            requested_workload=request,
            policy_version=POLICY_VERSION,
        )


def evaluate_policy(
    snapshot: GpuSnapshot,
    request: WorkloadRequest,
    config: PolicyConfig | None = None,
) -> PolicyDecision:
    """Convenience function for the small public library surface."""

    return PolicyEngine(config).evaluate(snapshot, request)
