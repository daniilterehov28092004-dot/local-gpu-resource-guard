from __future__ import annotations

import math

import pytest

from gpu_guard.domain import (
    DecisionResult,
    GpuDevice,
    GpuMemory,
    GpuSnapshot,
    GpuUtilization,
    GpuVendor,
    PolicyConfig,
    PolicyEngine,
    Priority,
    ReasonCode,
    TelemetryState,
    WorkloadRequest,
)


def make_snapshot(
    *,
    total: int = 20_000,
    used: int = 2_000,
    free: int = 18_000,
    gpu_utilization: float | None = 20.0,
    vendor: GpuVendor = GpuVendor.NVIDIA,
    state: TelemetryState = TelemetryState.AVAILABLE,
) -> GpuSnapshot:
    return GpuSnapshot(
        device=GpuDevice(index=0, name="Synthetic NVIDIA GPU", vendor=vendor),
        memory=GpuMemory(total_mb=total, used_mb=used, free_mb=free),
        utilization=GpuUtilization(percent=gpu_utilization),
        telemetry_state=state,
    )


def evaluate(snapshot: GpuSnapshot, requested: int = 0, priority: Priority = Priority.NORMAL):
    return PolicyEngine().evaluate(snapshot, WorkloadRequest(requested, priority))


@pytest.mark.parametrize(
    ("used", "expected", "reason"),
    [
        (79_900, DecisionResult.ALLOW, ReasonCode.SUFFICIENT_HEADROOM),
        (80_000, DecisionResult.WARN, ReasonCode.VRAM_WARNING_THRESHOLD),
        (80_100, DecisionResult.WARN, ReasonCode.VRAM_WARNING_THRESHOLD),
        (89_900, DecisionResult.WARN, ReasonCode.VRAM_WARNING_THRESHOLD),
        (90_000, DecisionResult.DENY, ReasonCode.VRAM_HARD_LIMIT),
        (90_100, DecisionResult.DENY, ReasonCode.VRAM_HARD_LIMIT),
    ],
)
def test_memory_threshold_boundaries(
    used: int, expected: DecisionResult, reason: ReasonCode
) -> None:
    total = 100_000
    decision = evaluate(make_snapshot(total=total, used=used, free=total - used))
    assert decision.result is expected
    assert decision.reason_code is reason


@pytest.mark.parametrize(
    ("requested", "expected", "reason"),
    [
        (14_927, DecisionResult.ALLOW, ReasonCode.SUFFICIENT_HEADROOM),
        (14_928, DecisionResult.ALLOW, ReasonCode.SUFFICIENT_HEADROOM),
        (14_929, DecisionResult.DENY, ReasonCode.INSUFFICIENT_REQUESTED_HEADROOM),
    ],
)
def test_requested_vram_safe_headroom_boundary(
    requested: int, expected: DecisionResult, reason: ReasonCode
) -> None:
    decision = evaluate(make_snapshot(), requested=requested)
    assert decision.result is expected
    assert decision.reason_code is reason
    assert decision.measurements.safe_headroom_mb == 3072


def test_free_vram_exactly_at_minimum_threshold_is_safe_for_zero_request() -> None:
    config = PolicyConfig(min_free_vram_mb=2048)
    snapshot = make_snapshot(total=10_000, used=7_952, free=2_048)
    decision = PolicyEngine(config).evaluate(snapshot, WorkloadRequest(0, Priority.CRITICAL))
    assert decision.result is DecisionResult.ALLOW
    assert decision.measurements.free_after_request_mb == 2_048


@pytest.mark.parametrize("requested", [-1, -(10**30)])
def test_negative_request_is_fail_safe_deny(requested: int) -> None:
    decision = evaluate(make_snapshot(), requested=requested)
    assert decision.result is DecisionResult.DENY
    assert decision.reason_code is ReasonCode.INVALID_REQUEST


@pytest.mark.parametrize("priority", [[], {}, "invalid", None])
def test_invalid_priority_is_fail_safe_deny(priority: object) -> None:
    request = WorkloadRequest(0, priority)  # type: ignore[arg-type]
    decision = PolicyEngine().evaluate(make_snapshot(), request)
    assert decision.result is DecisionResult.DENY
    assert decision.reason_code is ReasonCode.INVALID_REQUEST


def test_zero_request_is_valid() -> None:
    decision = evaluate(make_snapshot(), requested=0)
    assert decision.result is DecisionResult.ALLOW


def test_high_utilization_warns_when_memory_is_safe() -> None:
    decision = evaluate(make_snapshot(gpu_utilization=95.0))
    assert decision.result is DecisionResult.WARN
    assert decision.reason_code is ReasonCode.HIGH_GPU_UTILIZATION


def test_high_priority_uses_its_reserved_headroom() -> None:
    snapshot = make_snapshot(total=20_000, used=2_000, free=18_000)
    high = evaluate(snapshot, requested=15_951, priority=Priority.HIGH)
    normal = evaluate(snapshot, requested=14_929, priority=Priority.NORMAL)
    assert high.result is DecisionResult.ALLOW
    assert normal.result is DecisionResult.DENY


def test_critical_priority_never_bypasses_hard_limit() -> None:
    snapshot = make_snapshot(total=20_000, used=18_500, free=1_500)
    decision = evaluate(snapshot, requested=0, priority=Priority.CRITICAL)
    assert decision.result is DecisionResult.DENY
    assert decision.reason_code is ReasonCode.VRAM_HARD_LIMIT


def test_partial_telemetry_is_unknown() -> None:
    decision = evaluate(make_snapshot(state=TelemetryState.PARTIAL))
    assert decision.result is DecisionResult.UNKNOWN
    assert decision.reason_code is ReasonCode.TELEMETRY_UNAVAILABLE


def test_missing_utilization_is_unknown() -> None:
    decision = evaluate(make_snapshot(gpu_utilization=None))
    assert decision.result is DecisionResult.UNKNOWN
    assert decision.reason_code is ReasonCode.INVALID_TELEMETRY


def test_inconsistent_memory_is_unknown() -> None:
    decision = evaluate(make_snapshot(total=10_000, used=8_000, free=4_000))
    assert decision.result is DecisionResult.UNKNOWN
    assert decision.reason_code is ReasonCode.INVALID_TELEMETRY


def test_non_nvidia_vendor_is_unknown() -> None:
    decision = evaluate(make_snapshot(vendor=GpuVendor.AMD))
    assert decision.result is DecisionResult.UNKNOWN
    assert decision.reason_code is ReasonCode.UNSUPPORTED_GPU


def test_invalid_policy_configuration_is_unknown() -> None:
    config = PolicyConfig(warning_vram_percent=90.0, max_vram_percent=80.0)
    decision = PolicyEngine(config).evaluate(make_snapshot(), WorkloadRequest(0))
    assert decision.result is DecisionResult.UNKNOWN
    assert decision.reason_code is ReasonCode.POLICY_CONFIGURATION_ERROR


def test_policy_evaluation_is_deterministic_and_typed() -> None:
    snapshot = make_snapshot()
    request = WorkloadRequest(1024, Priority.HIGH, label="model test")
    first = PolicyEngine().evaluate(snapshot, request)
    second = PolicyEngine().evaluate(snapshot, request)
    assert first == second
    assert first.policy_version == "1"
    assert first.requested_workload == request


def test_model_helpers_are_safe() -> None:
    snapshot = make_snapshot()
    assert snapshot.is_valid
    assert snapshot.device.is_valid
    assert snapshot.memory.is_valid
    assert snapshot.utilization.is_valid
    assert math.isfinite(snapshot.utilization.percent or 0)
