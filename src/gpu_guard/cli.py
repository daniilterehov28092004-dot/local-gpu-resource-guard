"""Command-line interface for gpu-guard."""

from __future__ import annotations

import argparse
import sys
import traceback
from collections.abc import Callable, Sequence
from pathlib import Path

from .adapters import GpuAdapter, NvidiaNvmlAdapter
from .config import load_config, merge_config_overrides
from .domain import PolicyEngine, Priority, WorkloadRequest
from .errors import ConfigurationError, GpuGuardError
from .exit_codes import ExitCode, decision_exit_code
from .output import (
    config_payload,
    decision_payload,
    doctor_payload,
    dumps_payload,
    error_payload,
    process_payload,
    render_config,
    render_decision,
    render_doctor,
    render_error,
    render_processes,
    render_status,
    status_payload,
    version_payload,
)
from .services import MonitoringService, no_gpu_decision, run_doctor
from .version import __version__

AdapterFactory = Callable[[], GpuAdapter]
_COMMAND_NAMES = {"status", "processes", "check", "doctor", "config", "version", "watch"}


class _ArgumentParseError(ValueError):
    """Expected parser failure that belongs to the public configuration contract."""


class _ArgumentParser(argparse.ArgumentParser):
    """Argument parser that lets ``main`` emit stable application errors."""

    def error(self, message: str) -> None:
        raise _ArgumentParseError(message)


def _add_output_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json", dest="as_json", action="store_true", help="emit the versioned JSON contract"
    )
    parser.add_argument(
        "--debug", action="store_true", help="include a traceback for unexpected internal errors"
    )


def _add_gpu_option(parser: argparse.ArgumentParser, *, default: int | None = None) -> None:
    parser.add_argument(
        "--gpu", type=int, default=default, help="GPU index (default: all for status/processes)"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog="gpu-guard",
        description="Local-first GPU and VRAM safety decisions.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"gpu-guard {__version__}")
    subparsers = parser.add_subparsers(dest="command", parser_class=_ArgumentParser)

    status = subparsers.add_parser("status", help="show normalized GPU telemetry")
    _add_gpu_option(status)
    _add_output_options(status)

    processes = subparsers.add_parser("processes", help="show minimal GPU process metadata")
    _add_gpu_option(processes)
    _add_output_options(processes)

    check = subparsers.add_parser("check", help="evaluate whether a workload fits the policy")
    check.add_argument("--requested-vram", type=int, required=True, metavar="MIB")
    check.add_argument(
        "--priority",
        choices=[priority.value for priority in Priority],
        default=Priority.NORMAL.value,
    )
    _add_gpu_option(check, default=0)
    check.add_argument("--config", type=Path, help="explicit TOML config path")
    check.add_argument("--warning-vram-percent", type=float)
    check.add_argument("--max-vram-percent", type=float)
    check.add_argument("--min-free-vram-mb", type=int)
    check.add_argument("--utilization-warning-percent", type=float)
    _add_output_options(check)

    doctor = subparsers.add_parser("doctor", help="check local installation and adapter health")
    doctor.add_argument("--config", type=Path, help="explicit TOML config path")
    _add_output_options(doctor)

    config = subparsers.add_parser("config", help="inspect configuration")
    config_subparsers = config.add_subparsers(dest="config_command", parser_class=_ArgumentParser)
    config_show = config_subparsers.add_parser("show", help="show resolved configuration")
    config_show.add_argument("--config", type=Path, help="explicit TOML config path")
    _add_output_options(config_show)

    version = subparsers.add_parser("version", help="show package version")
    _add_output_options(version)

    watch = subparsers.add_parser("watch", help="refresh telemetry at a bounded interval")
    _add_gpu_option(watch)
    watch.add_argument("--interval", type=float, help="poll interval override in seconds")
    watch.add_argument(
        "--once", action="store_true", help="poll once and exit (useful for automation)"
    )
    watch.add_argument("--config", type=Path, help="explicit TOML config path")
    _add_output_options(watch)
    return parser


def create_adapter() -> GpuAdapter:
    """Create the default adapter; kept injectable for hardware-free tests."""

    return NvidiaNvmlAdapter()


def _emit_error(
    args: argparse.Namespace, command: str, error: GpuGuardError | str, code: ExitCode
) -> int:
    if getattr(args, "as_json", False):
        print(dumps_payload(error_payload(command, error)))
    else:
        render_error(command, error)
    if getattr(args, "debug", False) and isinstance(error, GpuGuardError):
        traceback.print_exc(file=sys.stderr)
    return int(code)


def _argument_command(argv: Sequence[str]) -> str:
    return next((token for token in argv if token in _COMMAND_NAMES), "cli")


def _emit_argument_error(argv: Sequence[str], message: str) -> int:
    error = ConfigurationError(f"Invalid command-line arguments: {message}")
    command = _argument_command(argv)
    if "--json" in argv:
        print(dumps_payload(error_payload(command, error)))
    else:
        render_error(command, error)
    return int(ExitCode.CONFIGURATION)


def _load_for_args(args: argparse.Namespace):
    result = load_config(getattr(args, "config", None))
    overrides = {
        "warning_vram_percent": getattr(args, "warning_vram_percent", None),
        "max_vram_percent": getattr(args, "max_vram_percent", None),
        "min_free_vram_mb": getattr(args, "min_free_vram_mb", None),
        "utilization_warning_percent": getattr(args, "utilization_warning_percent", None),
    }
    config = merge_config_overrides(result.config, **overrides)
    return type(result)(config=config, source_path=result.source_path)


def _run_status(args: argparse.Namespace, factory: AdapterFactory) -> int:
    adapter = factory()
    try:
        adapter.initialize()
        snapshots = MonitoringService(adapter).snapshots(args.gpu)
        if args.as_json:
            print(dumps_payload(status_payload(snapshots)))
        else:
            render_status(snapshots)
        return int(ExitCode.SUCCESS if snapshots else ExitCode.ENVIRONMENT)
    except GpuGuardError as exc:
        return _emit_error(args, "status", exc, ExitCode.ENVIRONMENT)
    finally:
        adapter.shutdown()


def _run_processes(args: argparse.Namespace, factory: AdapterFactory) -> int:
    adapter = factory()
    try:
        adapter.initialize()
        service = MonitoringService(adapter)
        devices = service.devices()
        processes = service.processes(args.gpu)
        if args.as_json:
            print(dumps_payload(process_payload(processes)))
        else:
            render_processes(processes)
        return int(ExitCode.SUCCESS if devices else ExitCode.ENVIRONMENT)
    except GpuGuardError as exc:
        return _emit_error(args, "processes", exc, ExitCode.ENVIRONMENT)
    finally:
        adapter.shutdown()


def _run_check(args: argparse.Namespace, factory: AdapterFactory) -> int:
    try:
        config_result = _load_for_args(args)
        priority = Priority(args.priority)
        request = WorkloadRequest(requested_vram_mb=args.requested_vram, priority=priority)
    except (ConfigurationError, ValueError) as exc:
        error = exc if isinstance(exc, GpuGuardError) else ConfigurationError(str(exc))
        return _emit_error(args, "check", error, ExitCode.CONFIGURATION)
    adapter = factory()
    try:
        adapter.initialize()
        snapshots = MonitoringService(adapter).snapshots(args.gpu)
        if snapshots:
            decision = PolicyEngine(config_result.config).evaluate(snapshots[0], request)
            device_name = snapshots[0].device.name
        else:
            decision = no_gpu_decision(config_result.config, request)
            device_name = None
        if args.as_json:
            print(
                dumps_payload(
                    {
                        "schema_version": "1",
                        "command": "check",
                        "status": "ok" if snapshots else "no_gpu",
                        "device": {
                            "index": snapshots[0].device.index,
                            "uuid": snapshots[0].device.uuid,
                            "vendor": snapshots[0].device.vendor.value,
                            "name": snapshots[0].device.name,
                        }
                        if snapshots
                        else None,
                        "decision": decision_payload(decision),
                    }
                )
            )
        else:
            render_decision(decision, device_name)
        return int(decision_exit_code(decision.result, decision.reason_code))
    except GpuGuardError as exc:
        return _emit_error(args, "check", exc, ExitCode.ENVIRONMENT)
    finally:
        adapter.shutdown()


def _run_doctor(args: argparse.Namespace, factory: AdapterFactory) -> int:
    try:
        config_result = _load_for_args(args)
    except ConfigurationError as exc:
        return _emit_error(args, "doctor", exc, ExitCode.CONFIGURATION)
    adapter = factory()
    try:
        result = run_doctor(adapter, config_result)
        if args.as_json:
            print(dumps_payload(doctor_payload(result)))
        else:
            render_doctor(result)
        if result.status.value == "FAILED":
            return int(ExitCode.INTERNAL)
        if result.status.value == "PARTIAL":
            return int(ExitCode.ENVIRONMENT)
        return int(ExitCode.SUCCESS)
    except GpuGuardError as exc:
        return _emit_error(args, "doctor", exc, ExitCode.ENVIRONMENT)
    finally:
        adapter.shutdown()


def _run_config_show(args: argparse.Namespace) -> int:
    try:
        result = load_config(args.config)
    except ConfigurationError as exc:
        return _emit_error(args, "config", exc, ExitCode.CONFIGURATION)
    if args.as_json:
        print(dumps_payload(config_payload(result)))
    else:
        render_config(result)
    return int(ExitCode.SUCCESS)


def _run_version(args: argparse.Namespace) -> int:
    if args.as_json:
        print(dumps_payload(version_payload()))
    else:
        print(f"gpu-guard {__version__}")
    return int(ExitCode.SUCCESS)


def _run_watch(args: argparse.Namespace, factory: AdapterFactory) -> int:
    try:
        from .services.watch import run_watch

        return int(run_watch(args, factory))
    except ImportError:
        return _emit_error(
            args, "watch", "Watch service is not available in this build.", ExitCode.INTERNAL
        )


def main(argv: Sequence[str] | None = None, adapter_factory: AdapterFactory | None = None) -> int:
    """Run the CLI and return a stable integer exit code."""

    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    try:
        args = parser.parse_args(raw_argv)
    except _ArgumentParseError as exc:
        return _emit_argument_error(raw_argv, str(exc))
    factory = adapter_factory or create_adapter
    if args.command is None:
        parser.print_help()
        return int(ExitCode.SUCCESS)
    if args.command == "status":
        return _run_status(args, factory)
    if args.command == "processes":
        return _run_processes(args, factory)
    if args.command == "check":
        return _run_check(args, factory)
    if args.command == "doctor":
        return _run_doctor(args, factory)
    if args.command == "config":
        if args.config_command != "show":
            parser.parse_args(["config", "--help"])
        return _run_config_show(args)
    if args.command == "version":
        return _run_version(args)
    if args.command == "watch":
        return _run_watch(args, factory)
    return int(ExitCode.INTERNAL)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
