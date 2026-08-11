"""Stable process exit codes for CLI and machine consumers."""

from enum import IntEnum

from .domain.enums import DecisionResult, ReasonCode


class ExitCode(IntEnum):
    SUCCESS = 0
    WARN = 10
    DENY = 20
    ENVIRONMENT = 30
    CONFIGURATION = 40
    INTERNAL = 50


def decision_exit_code(result: DecisionResult, reason: ReasonCode) -> ExitCode:
    if result is DecisionResult.ALLOW:
        return ExitCode.SUCCESS
    if result is DecisionResult.WARN:
        return ExitCode.WARN
    if result is DecisionResult.DENY:
        if reason is ReasonCode.INVALID_REQUEST:
            return ExitCode.CONFIGURATION
        return ExitCode.DENY
    if reason is ReasonCode.POLICY_CONFIGURATION_ERROR:
        return ExitCode.CONFIGURATION
    return ExitCode.ENVIRONMENT
