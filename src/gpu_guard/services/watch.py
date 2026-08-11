"""Bounded polling watch service."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from ..adapters.base import GpuAdapter
from ..config import load_config, merge_config_overrides
from ..errors import ConfigurationError, GpuGuardError
from ..exit_codes import ExitCode
from ..output.human import render_error, render_status
from ..output.json_output import dumps_payload, error_payload, status_payload
from .monitoring import MonitoringService


def run_watch(
    args: Any,
    factory: Callable[[], GpuAdapter],
    *,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> int:
    """Run bounded polling until ``--once`` or Ctrl+C.

    With ``--json`` each poll is one complete JSON object followed by a newline
    (JSON Lines). The stream can be consumed incrementally by an automation
    client without parsing terminal text.
    """

    try:
        config_result = load_config(getattr(args, "config", None))
        config = merge_config_overrides(
            config_result.config,
            poll_interval_seconds=getattr(args, "interval", None),
        )
    except ConfigurationError as exc:
        if getattr(args, "as_json", False):
            print(dumps_payload(error_payload("watch", exc)))
        else:
            render_error("watch", exc)
        return int(ExitCode.CONFIGURATION)

    adapter = factory()
    last_error: tuple[str, float] | None = None
    try:
        adapter.initialize()
        iteration = 0
        while True:
            snapshots = ()
            try:
                snapshots = MonitoringService(adapter).snapshots(getattr(args, "gpu", None))
                if getattr(args, "as_json", False):
                    payload = status_payload(snapshots)
                    payload["command"] = "watch"
                    payload["poll_index"] = iteration
                    print(dumps_payload(payload), end="", flush=True)
                else:
                    if iteration:
                        print("---")
                    render_status(snapshots)
                last_error = None
            except GpuGuardError as exc:
                now = monotonic_fn()
                fingerprint = f"{exc.code}:{exc.message}"
                if last_error is None or last_error[0] != fingerprint or now - last_error[1] >= 30:
                    if getattr(args, "as_json", False):
                        print(dumps_payload(error_payload("watch", exc)), end="", flush=True)
                    else:
                        render_error("watch", exc)
                    last_error = (fingerprint, now)
            iteration += 1
            if getattr(args, "once", False):
                return int(ExitCode.SUCCESS if snapshots else ExitCode.ENVIRONMENT)
            sleep_fn(config.poll_interval_seconds)
    except KeyboardInterrupt:
        if not getattr(args, "as_json", False):
            print("WATCH stopped.")
        return int(ExitCode.SUCCESS)
    except GpuGuardError as exc:
        if getattr(args, "as_json", False):
            print(dumps_payload(error_payload("watch", exc)))
        else:
            render_error("watch", exc)
        return int(ExitCode.ENVIRONMENT)
    finally:
        adapter.shutdown()
