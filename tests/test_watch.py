from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from test_cli import FakeAdapter, make_snapshot, write_config

from gpu_guard.cli import main
from gpu_guard.services.watch import run_watch


def watch_args(config: Path, **overrides):
    values = {
        "config": config,
        "gpu": None,
        "interval": None,
        "once": True,
        "as_json": True,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_watch_once_streams_one_json_object_and_cleans_up(capsys, tmp_path: Path) -> None:
    adapter = FakeAdapter((make_snapshot(),))
    exit_code = run_watch(watch_args(write_config(tmp_path)), lambda: adapter)
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["command"] == "watch"
    assert payload["poll_index"] == 0
    assert adapter.shutdown_count == 1


def test_watch_ctrl_c_is_clean_and_shuts_down(capsys, tmp_path: Path) -> None:
    adapter = FakeAdapter((make_snapshot(),))
    sleep_calls: list[float] = []

    def interrupt(_interval: float) -> None:
        sleep_calls.append(_interval)
        raise KeyboardInterrupt

    args = watch_args(write_config(tmp_path), once=False, as_json=False)
    exit_code = run_watch(args, lambda: adapter, sleep_fn=interrupt)
    output = capsys.readouterr().out
    assert exit_code == 0
    assert sleep_calls == [2.0]
    assert "WATCH stopped." in output
    assert adapter.shutdown_count == 1


def test_watch_cli_once_uses_project_config(capsys, tmp_path: Path) -> None:
    adapter = FakeAdapter((make_snapshot(),))
    exit_code = main(
        [
            "watch",
            "--once",
            "--json",
            "--config",
            str(write_config(tmp_path)),
        ],
        adapter_factory=lambda: adapter,
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["status"] == "ok"


def test_watch_invalid_interval_is_configuration_error(capsys, tmp_path: Path) -> None:
    adapter = FakeAdapter((make_snapshot(),))
    exit_code = main(
        [
            "watch",
            "--once",
            "--json",
            "--interval",
            "0.01",
            "--config",
            str(write_config(tmp_path)),
        ],
        adapter_factory=lambda: adapter,
    )
    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 40
    assert payload["error"]["code"] == "POLICY_CONFIGURATION_ERROR"
