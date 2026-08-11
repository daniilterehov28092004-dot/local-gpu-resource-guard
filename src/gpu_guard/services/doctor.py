"""Offline installation and adapter diagnostics."""

from __future__ import annotations

import platform
import sys
from dataclasses import dataclass
from enum import StrEnum

from .. import __version__
from ..adapters.base import GpuAdapter
from ..config.loader import ConfigLoadResult
from ..domain.policy import PolicyEngine


class DoctorStatus(StrEnum):
    VERIFIED = "VERIFIED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class DoctorCheck:
    name: str
    status: DoctorStatus
    message: str


@dataclass(frozen=True, slots=True)
class DoctorResult:
    status: DoctorStatus
    checks: tuple[DoctorCheck, ...]

    @property
    def healthy(self) -> bool:
        return self.status is DoctorStatus.VERIFIED


def run_doctor(adapter: GpuAdapter, config_result: ConfigLoadResult) -> DoctorResult:
    """Run bounded local checks and never contact a remote service."""

    checks: list[DoctorCheck] = []
    version_ok = sys.version_info >= (3, 11)
    checks.append(
        DoctorCheck(
            "package",
            DoctorStatus.VERIFIED,
            f"gpu-guard {__version__}",
        )
    )
    checks.append(
        DoctorCheck(
            "python",
            DoctorStatus.VERIFIED if version_ok else DoctorStatus.FAILED,
            f"Python {platform.python_version()} ("
            f"{'supported' if version_ok else 'requires 3.11+'})",
        )
    )
    checks.append(DoctorCheck("os", DoctorStatus.VERIFIED, platform.system() or "unknown"))
    config_errors = config_result.config.validation_errors()
    checks.append(
        DoctorCheck(
            "config",
            DoctorStatus.VERIFIED if not config_errors else DoctorStatus.FAILED,
            "Configuration is valid." if not config_errors else "; ".join(config_errors),
        )
    )
    policy_errors = PolicyEngine(config_result.config).config.validation_errors()
    checks.append(
        DoctorCheck(
            "policy",
            DoctorStatus.VERIFIED if not policy_errors else DoctorStatus.FAILED,
            "Policy configuration is valid." if not policy_errors else "; ".join(policy_errors),
        )
    )
    health = adapter.health_check()
    if not health.available and health.device_count == 0 and "No NVIDIA GPU" in health.message:
        adapter_status = DoctorStatus.PARTIAL
    else:
        adapter_status = DoctorStatus.VERIFIED if health.available else DoctorStatus.FAILED
    checks.append(DoctorCheck("adapter", adapter_status, health.message))
    if health.available:
        checks.append(
            DoctorCheck(
                "gpu_discovery",
                DoctorStatus.VERIFIED if health.device_count > 0 else DoctorStatus.PARTIAL,
                f"{health.device_count} NVIDIA GPU(s) detected.",
            )
        )
    else:
        checks.append(DoctorCheck("gpu_discovery", DoctorStatus.PARTIAL, health.message))
    if any(check.status is DoctorStatus.FAILED for check in checks):
        overall = DoctorStatus.FAILED
    elif any(check.status is DoctorStatus.PARTIAL for check in checks):
        overall = DoctorStatus.PARTIAL
    else:
        overall = DoctorStatus.VERIFIED
    return DoctorResult(status=overall, checks=tuple(checks))
