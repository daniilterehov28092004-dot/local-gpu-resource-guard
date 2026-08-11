"""Readable terminal output with no ANSI or private process metadata."""

from __future__ import annotations

import re
import sys
from collections.abc import Iterable
from typing import TextIO

from ..config.loader import ConfigLoadResult
from ..domain.models import GpuProcess, GpuSnapshot, PolicyDecision
from ..errors import GpuGuardError
from ..services.doctor import DoctorResult

_ANSI_SEQUENCE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\)|[@-_])")
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


def _display_text(value: object, fallback: str = "unknown") -> str:
    """Sanitize untrusted display text without mutating canonical domain data."""

    text = str(value)
    text = _ANSI_SEQUENCE.sub("", text)
    text = _CONTROL_CHARACTERS.sub("", text)
    return text or fallback


def _gb(mb: int | None) -> str:
    return "unknown" if mb is None else f"{mb / 1024:.1f} GB"


def _write(lines: Iterable[str], stream: TextIO | None = None) -> None:
    (stream or sys.stdout).write("\n".join(lines) + "\n")


def render_status(snapshots: tuple[GpuSnapshot, ...], stream: TextIO | None = None) -> None:
    if not snapshots:
        _write(["GPU", "No supported NVIDIA GPU detected.", "STATUS", "NO_GPU"], stream)
        return
    lines: list[str] = []
    for position, snapshot in enumerate(snapshots):
        if position:
            lines.append("")
        lines.extend(
            [
                f"GPU {snapshot.device.index}",
                f"{_display_text(snapshot.device.name)} ({snapshot.device.vendor.value})",
                "VRAM",
                f"Used: {_gb(snapshot.memory.used_mb)}",
                f"Free: {_gb(snapshot.memory.free_mb)}",
                f"Total: {_gb(snapshot.memory.total_mb)}",
                "GPU UTILIZATION",
                f"{snapshot.utilization.percent:.1f}%"
                if snapshot.utilization.percent is not None
                else "unknown",
                "GPU PROCESSES",
                str(len(snapshot.processes)),
                "TELEMETRY",
                snapshot.telemetry_state.value.upper(),
            ]
        )
    _write(lines, stream)


def render_processes(processes: tuple[GpuProcess, ...], stream: TextIO | None = None) -> None:
    if not processes:
        _write(["GPU PROCESSES", "No GPU processes reported."], stream)
        return
    lines = ["GPU PROCESSES", "PID  GPU  VRAM  NAME"]
    lines.extend(
        f"{process.pid:<4} {process.gpu_index:<4} {_gb(process.memory_used_mb):<6} "
        f"{_display_text(process.safe_name, 'UNKNOWN_NAME')}"
        for process in processes
    )
    _write(lines, stream)


def render_decision(
    decision: PolicyDecision, device_name: str | None = None, stream: TextIO | None = None
) -> None:
    lines = ["DECISION", decision.result.value, f"REASON: {decision.reason_code.value}"]
    if device_name:
        lines.insert(0, f"GPU: {_display_text(device_name)}")
    lines.extend(
        [
            f"REQUESTED: {decision.requested_workload.requested_vram_mb} MiB",
            f"PRIORITY: {decision.requested_workload.priority.value}",
            f"EXPLANATION: {decision.explanation}",
        ]
    )
    _write(lines, stream)


def render_doctor(result: DoctorResult, stream: TextIO | None = None) -> None:
    lines = ["DOCTOR", f"STATUS: {result.status.value}"]
    lines.extend(
        f"{check.status.value:<8} {_display_text(check.name)}: {_display_text(check.message)}"
        for check in result.checks
    )
    _write(lines, stream)


def render_config(result: ConfigLoadResult, stream: TextIO | None = None) -> None:
    config = result.config
    lines = [
        "CONFIGURATION",
        f"Source: {_display_text(result.source_path or 'defaults')}",
        f"Schema version: {config.schema_version}",
        f"Policy version: {config.policy_version}",
        f"Warning VRAM: {config.warning_vram_percent:g}%",
        f"Hard VRAM: {config.max_vram_percent:g}%",
        f"Minimum free VRAM: {config.min_free_vram_mb} MiB",
        f"Poll interval: {config.poll_interval_seconds:g}s",
        f"GPU utilization warning: {config.utilization_warning_percent:g}%",
    ]
    lines.extend(
        f"Reserved headroom ({priority.value}): {value} MiB"
        for priority, value in config.reserved_headroom_mb.items()
    )
    _write(lines, stream)


def render_error(command: str, error: GpuGuardError | str, stream: TextIO | None = None) -> None:
    output = stream or sys.stderr
    if isinstance(error, GpuGuardError):
        _write(
            [f"ERROR [{error.code}] ({_display_text(command)}): {_display_text(error.message)}"],
            output,
        )
    else:
        _write([f"ERROR ({_display_text(command)}): {_display_text(error)}"], output)
