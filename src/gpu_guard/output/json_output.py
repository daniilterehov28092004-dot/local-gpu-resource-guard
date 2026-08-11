"""Versioned machine-readable output contract."""

from __future__ import annotations

import json
from typing import Any

from .. import __version__
from ..config.loader import ConfigLoadResult
from ..domain.models import GpuProcess, GpuSnapshot, PolicyDecision
from ..errors import GpuGuardError
from ..services.doctor import DoctorResult

SCHEMA_VERSION = "1"


def _process_dict(process: GpuProcess) -> dict[str, Any]:
    return {
        "pid": process.pid,
        "name": process.safe_name,
        "gpu_index": process.gpu_index,
        "memory_used_mb": process.memory_used_mb,
    }


def _snapshot_dict(snapshot: GpuSnapshot) -> dict[str, Any]:
    return {
        "index": snapshot.device.index,
        "uuid": snapshot.device.uuid,
        "vendor": snapshot.device.vendor.value,
        "name": snapshot.device.name,
        "telemetry_state": snapshot.telemetry_state.value,
        "memory": {
            "total_mb": snapshot.memory.total_mb,
            "used_mb": snapshot.memory.used_mb,
            "free_mb": snapshot.memory.free_mb,
        },
        "utilization_percent": snapshot.utilization.percent,
        "temperature_c": snapshot.temperature_c,
        "processes": [_process_dict(process) for process in snapshot.processes],
    }


def decision_payload(decision: PolicyDecision) -> dict[str, Any]:
    request = decision.requested_workload
    measurements = decision.measurements
    thresholds = decision.thresholds
    return {
        "result": decision.result.value,
        "reason_code": decision.reason_code.value,
        "explanation": decision.explanation,
        "measurements": {
            "total_vram_mb": measurements.total_vram_mb,
            "used_vram_mb": measurements.used_vram_mb,
            "free_vram_mb": measurements.free_vram_mb,
            "memory_utilization_percent": measurements.memory_utilization_percent,
            "gpu_utilization_percent": measurements.gpu_utilization_percent,
            "safe_headroom_mb": measurements.safe_headroom_mb,
            "free_after_request_mb": measurements.free_after_request_mb,
        },
        "thresholds": {
            "warning_vram_percent": thresholds.warning_vram_percent,
            "max_vram_percent": thresholds.max_vram_percent,
            "min_free_vram_mb": thresholds.min_free_vram_mb,
            "reserved_headroom_mb": thresholds.reserved_headroom_mb,
            "utilization_warning_percent": thresholds.utilization_warning_percent,
        },
        "requested_workload": {
            "requested_vram_mb": request.requested_vram_mb,
            "priority": request.priority.value
            if hasattr(request.priority, "value")
            else str(request.priority),
            "label": request.label,
        },
        "policy_version": decision.policy_version,
    }


def status_payload(snapshots: tuple[GpuSnapshot, ...]) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "command": "status",
        "status": "ok" if snapshots else "no_gpu",
        "devices": [_snapshot_dict(snapshot) for snapshot in snapshots],
    }


def process_payload(processes: tuple[GpuProcess, ...]) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "command": "processes",
        "status": "ok" if processes else "no_gpu_or_no_processes",
        "processes": [_process_dict(process) for process in processes],
    }


def error_payload(
    command: str, error: GpuGuardError | str, *, code: str | None = None
) -> dict[str, Any]:
    if isinstance(error, GpuGuardError):
        message = error.message
        error_code = str(error.code)
    else:
        message = error
        error_code = code or "INTERNAL_ERROR"
    return {
        "schema_version": SCHEMA_VERSION,
        "command": command,
        "status": "error",
        "error": {"code": error_code, "message": message},
    }


def doctor_payload(result: DoctorResult) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "command": "doctor",
        "status": result.status.value.lower(),
        "checks": [
            {"name": check.name, "status": check.status.value, "message": check.message}
            for check in result.checks
        ],
    }


def config_payload(result: ConfigLoadResult) -> dict[str, Any]:
    config = result.config
    return {
        "schema_version": SCHEMA_VERSION,
        "command": "config",
        "status": "ok",
        "source_path": result.source_path,
        "config": {
            "schema_version": config.schema_version,
            "policy_version": config.policy_version,
            "warning_vram_percent": config.warning_vram_percent,
            "max_vram_percent": config.max_vram_percent,
            "min_free_vram_mb": config.min_free_vram_mb,
            "poll_interval_seconds": config.poll_interval_seconds,
            "utilization_warning_percent": config.utilization_warning_percent,
            "priorities": {
                priority.value: {"reserved_headroom_mb": config.reserved_headroom_mb[priority]}
                for priority in config.reserved_headroom_mb
            },
        },
    }


def version_payload() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "command": "version", "version": __version__}


def dumps_payload(payload: dict[str, Any]) -> str:
    """Serialize with deterministic formatting and reject non-finite floats."""

    return json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
