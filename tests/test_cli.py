from __future__ import annotations

import json
from dataclasses import replace
from io import StringIO
from pathlib import Path

from gpu_guard.adapters import AdapterHealth, GpuAdapter
from gpu_guard.cli import build_parser, main
from gpu_guard.domain import (
    GpuDevice,
    GpuMemory,
    GpuProcess,
    GpuSnapshot,
    GpuUtilization,
    GpuVendor,
    TelemetryState,
)
from gpu_guard.output.human import render_processes, render_status
from gpu_guard.output.json_output import dumps_payload, status_payload


class FakeAdapter(GpuAdapter):
    def __init__(self, snapshots: tuple[GpuSnapshot, ...] = ()) -> None:
        self.snapshots = snapshots
        self.initialized = False
        self.shutdown_count = 0

    def initialize(self) -> None:
        self.initialized = True

    def shutdown(self) -> None:
        self.shutdown_count += 1
        self.initialized = False

    def detect_devices(self) -> tuple[GpuDevice, ...]:
        return tuple(snapshot.device for snapshot in self.snapshots)

    def get_device_snapshot(self, index: int) -> GpuSnapshot:
        for snapshot in self.snapshots:
            if snapshot.device.index == index:
                return snapshot
        raise RuntimeError("missing device")

    def get_processes(self, index: int) -> tuple[GpuProcess, ...]:
        return self.get_device_snapshot(index).processes

    def health_check(self) -> AdapterHealth:
        if not self.snapshots:
            return AdapterHealth(False, "No NVIDIA GPU was detected.")
        return AdapterHealth(True, "NVIDIA NVML is available.", len(self.snapshots))


def make_snapshot(index: int = 0, *, used: int = 2_000, free: int = 18_000) -> GpuSnapshot:
    return GpuSnapshot(
        device=GpuDevice(
            index=index, name=f"Fake GPU {index}", vendor=GpuVendor.NVIDIA, uuid=f"GPU-{index}"
        ),
        memory=GpuMemory(total_mb=20_000, used_mb=used, free_mb=free),
        utilization=GpuUtilization(percent=20.0),
        telemetry_state=TelemetryState.AVAILABLE,
        processes=(
            GpuProcess(pid=1234 + index, name="worker.exe", gpu_index=index, memory_used_mb=512),
        ),
    )


def write_config(tmp_path: Path) -> Path:
    path = tmp_path / "config.toml"
    path.write_text('schema_version = "1"\npolicy_version = "1"\n', encoding="utf-8")
    return path


def test_help_and_version_parser() -> None:
    args = build_parser().parse_args(["version", "--json"])
    assert args.command == "version"
    assert args.as_json is True


def test_malformed_typed_argument_is_json_configuration_error(capsys) -> None:
    exit_code = main(["check", "--requested-vram", "not-a-number", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 40
    assert payload == {
        "schema_version": "1",
        "command": "check",
        "status": "error",
        "error": {
            "code": "CONFIGURATION_ERROR",
            "message": "Invalid command-line arguments: argument --requested-vram: "
            "invalid int value: 'not-a-number'",
        },
    }


def test_malformed_typed_argument_is_human_configuration_error(capsys) -> None:
    exit_code = main(["check", "--requested-vram", "not-a-number"])
    captured = capsys.readouterr()
    assert exit_code == 40
    assert "ERROR [CONFIGURATION_ERROR] (check):" in captured.err
    assert "not-a-number" in captured.err
    assert "usage:" not in captured.err
    assert "traceback" not in captured.err.lower()


def test_another_malformed_typed_argument_is_controlled(capsys) -> None:
    exit_code = main(["status", "--gpu", "not-an-index", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 40
    assert payload["command"] == "status"
    assert payload["error"]["code"] == "CONFIGURATION_ERROR"


def test_invalid_utf8_config_is_json_configuration_error(capsys, tmp_path: Path) -> None:
    path = tmp_path / "invalid-utf8.toml"
    path.write_bytes(b"warning_vram_percent = \xff")
    exit_code = main(["config", "show", "--config", str(path), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 40
    assert payload["error"]["code"] == "CONFIGURATION_ERROR"
    assert "UTF-8" in payload["error"]["message"]


def test_invalid_utf8_config_is_human_configuration_error(capsys, tmp_path: Path) -> None:
    path = tmp_path / "invalid-utf8.toml"
    path.write_bytes(b"warning_vram_percent = \xff")
    exit_code = main(["config", "show", "--config", str(path)])
    captured = capsys.readouterr()
    assert exit_code == 40
    assert "UTF-8" in captured.err
    assert "Traceback" not in captured.err


def test_check_rejects_inert_poll_interval_override(capsys) -> None:
    exit_code = main(["check", "--requested-vram", "1024", "--poll-interval-seconds", "1"])
    captured = capsys.readouterr()
    assert exit_code == 40
    assert "unrecognized arguments" in captured.err


def test_human_output_sanitizes_terminal_controls() -> None:
    control = chr(27) + "[31m"
    snapshot = make_snapshot()
    snapshot = replace(
        snapshot,
        device=replace(snapshot.device, name=control + "GPU Ж" + chr(10) + "name"),
        processes=(GpuProcess(pid=1, name=control + "worker Ж" + chr(13), gpu_index=0),),
    )
    human = StringIO()
    render_status((snapshot,), human)
    render_processes(snapshot.processes, human)
    output = human.getvalue()
    assert chr(27) not in output
    assert "[31m" not in output
    assert "GPU Жname" in output
    assert "worker Ж" in output

    machine = dumps_payload(status_payload((snapshot,)))
    assert chr(27) not in machine
    assert r"\u001b" in machine


def test_status_json_has_stable_device_identity(capsys) -> None:
    adapter = FakeAdapter(
        (
            make_snapshot(),
            make_snapshot(1),
        )
    )
    exit_code = main(["status", "--json"], adapter_factory=lambda: adapter)
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["schema_version"] == "1"
    assert [device["index"] for device in payload["devices"]] == [0, 1]
    assert payload["devices"][0]["uuid"] == "GPU-0"
    assert adapter.shutdown_count == 1


def test_status_no_gpu_is_valid_json_and_controlled(capsys) -> None:
    exit_code = main(["status", "--json"], adapter_factory=lambda: FakeAdapter())
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 30
    assert payload["status"] == "no_gpu"
    assert payload["devices"] == []


def test_processes_gpu_selection_and_human_output(capsys) -> None:
    exit_code = main(
        ["processes", "--gpu", "1"],
        adapter_factory=lambda: FakeAdapter((make_snapshot(), make_snapshot(1))),
    )
    output = capsys.readouterr().out
    assert exit_code == 0
    assert "1235" in output
    assert "worker.exe" in output
    assert "1234" not in output


def test_invalid_gpu_index_is_json_error(capsys) -> None:
    exit_code = main(
        ["processes", "--gpu", "9", "--json"],
        adapter_factory=lambda: FakeAdapter((make_snapshot(),)),
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 30
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "DEVICE_NOT_FOUND"


def test_check_allow_warn_deny_exit_codes(capsys, tmp_path: Path) -> None:
    config = write_config(tmp_path)
    allow = main(
        ["check", "--requested-vram", "1024", "--config", str(config), "--json"],
        adapter_factory=lambda: FakeAdapter((make_snapshot(),)),
    )
    allow_payload = json.loads(capsys.readouterr().out)
    assert allow == 0
    assert allow_payload["decision"]["result"] == "ALLOW"

    warn = main(
        ["check", "--requested-vram", "512", "--config", str(config), "--json"],
        adapter_factory=lambda: FakeAdapter((make_snapshot(used=16_000, free=4_000),)),
    )
    warn_payload = json.loads(capsys.readouterr().out)
    assert warn == 10
    assert warn_payload["decision"]["reason_code"] == "VRAM_WARNING_THRESHOLD"

    deny = main(
        ["check", "--requested-vram", "4096", "--config", str(config), "--json"],
        adapter_factory=lambda: FakeAdapter((make_snapshot(used=18_500, free=1_500),)),
    )
    deny_payload = json.loads(capsys.readouterr().out)
    assert deny == 20
    assert deny_payload["decision"]["reason_code"] == "VRAM_HARD_LIMIT"


def test_check_negative_request_is_configuration_exit(capsys, tmp_path: Path) -> None:
    exit_code = main(
        ["check", "--requested-vram", "-1", "--config", str(write_config(tmp_path)), "--json"],
        adapter_factory=lambda: FakeAdapter((make_snapshot(),)),
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 40
    assert payload["decision"]["result"] == "DENY"
    assert payload["decision"]["reason_code"] == "INVALID_REQUEST"


def test_check_no_gpu_returns_unknown_decision(capsys, tmp_path: Path) -> None:
    exit_code = main(
        ["check", "--requested-vram", "1024", "--config", str(write_config(tmp_path)), "--json"],
        adapter_factory=lambda: FakeAdapter(),
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 30
    assert payload["decision"]["result"] == "UNKNOWN"
    assert payload["decision"]["reason_code"] == "NO_GPU"


def test_doctor_healthy_fake(capsys, tmp_path: Path) -> None:
    exit_code = main(
        ["doctor", "--config", str(write_config(tmp_path)), "--json"],
        adapter_factory=lambda: FakeAdapter((make_snapshot(),)),
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["status"] == "verified"
    assert all(check["status"] == "VERIFIED" for check in payload["checks"])


def test_doctor_no_gpu_is_partial(capsys, tmp_path: Path) -> None:
    exit_code = main(
        ["doctor", "--config", str(write_config(tmp_path)), "--json"],
        adapter_factory=lambda: FakeAdapter(),
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 30
    assert payload["status"] == "partial"


def test_config_show_and_version_json(capsys, tmp_path: Path) -> None:
    config_exit = main(["config", "show", "--config", str(write_config(tmp_path)), "--json"])
    config_payload = json.loads(capsys.readouterr().out)
    assert config_exit == 0
    assert config_payload["config"]["schema_version"] == "1"

    version_exit = main(["version", "--json"])
    version_payload = json.loads(capsys.readouterr().out)
    assert version_exit == 0
    assert version_payload["version"] == "0.1.0"
