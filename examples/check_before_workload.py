"""Vendor-neutral example: ask gpu-guard before starting a workload.

This example only makes the decision request. It intentionally does not start,
stop, or modify any workload or process.
"""

from __future__ import annotations

import json
import subprocess
import sys


def main() -> int:
    requested_vram_mb = 6144
    completed = subprocess.run(
        ["gpu-guard", "check", "--requested-vram", str(requested_vram_mb), "--json"],
        check=False,
        capture_output=True,
        text=True,
    )
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        print("gpu-guard returned invalid JSON", file=sys.stderr)
        return 50

    decision = payload.get("decision", {})
    result = decision.get("result", "UNKNOWN")
    reason = decision.get("reason_code", "UNKNOWN")
    print(f"gpu-guard decision: {result} ({reason})")

    if result == "ALLOW":
        print("Workload may be started by the caller's own bounded policy.")
        return 0
    if result == "WARN":
        print("Tell the user or choose a lower-resource strategy before continuing.")
        return 10
    print("Do not start the heavy workload automatically.")
    return completed.returncode if completed.returncode else 30


if __name__ == "__main__":
    raise SystemExit(main())
