# Local GPU Resource Guard

Local GPU Resource Guard (`gpu-guard`) is a local-first open-source utility for
making deterministic, read-only safety decisions before starting GPU workloads
that compete for VRAM.

The product pipeline is deliberately small:

`GPU telemetry → generic models → policy → decision → human output / JSON`

It observes and decides. It does not kill, suspend, throttle, reset, or
otherwise control processes.

## Why it exists

Multiple local AI, ML, rendering, and compute workloads can load the same GPU.
Without a shared view of VRAM headroom, a new workload can trigger an out of
memory failure, renderer crash, latency spike, or an unstable development
workflow. `gpu-guard` gives a human or an automation client a bounded answer
before the workload starts.

## Features in v0.1.0

- NVIDIA NVML adapter with graceful no-driver/no-GPU behavior.
- Hardware-independent policy engine with `ALLOW`, `WARN`, `DENY`, and
  `UNKNOWN` results.
- Exact VRAM warning/hard thresholds, priority-specific reserved headroom, and
  requested-VRAM fit checks.
- Multi-GPU discovery and explicit `--gpu` selection.
- Minimal process metadata: PID, GPU index, name when safely available, and
  per-process GPU memory when the driver reports it.
- Stable versioned JSON for scripts and automation.
- Bounded `watch` polling with clean Ctrl+C handling and optional JSON Lines.
- Offline-capable after installation; no account, cloud backend, analytics, or
  telemetry upload.

AMD and Intel adapters are not simulated. They report an explicit unsupported
state until independently implemented and tested.

## Installation

From a released wheel:

```text
python -m pip install local_gpu_resource_guard-0.1.0-py3-none-any.whl
gpu-guard --help
```

The package supports Python 3.11 and newer CPython releases for which the
declared dependencies install. NVIDIA driver/NVML availability is optional at
install time; a machine without an NVIDIA GPU still receives controlled CLI
results.

## Quick start

```text
gpu-guard status
gpu-guard processes
gpu-guard check --requested-vram 4096 --priority high
gpu-guard doctor
gpu-guard config show
gpu-guard version
```

For a machine-readable decision:

```text
gpu-guard check --requested-vram 6144 --json
```

Automation should read `decision.result` and `decision.reason_code`, not parse
human text. A `DENY` or `UNKNOWN` result must not be treated as permission to
start a heavy workload.

## CLI

| Command | Purpose |
| --- | --- |
| `status` | Show every discovered GPU, memory, utilization, temperature when available, and process count. |
| `processes` | Show minimal GPU process metadata. |
| `check` | Evaluate a workload request for one GPU; `--gpu` defaults to 0. |
| `doctor` | Check package, Python, OS, policy, config, adapter, and discovery status. |
| `config show` | Show resolved TOML configuration and its source. |
| `version` | Print the package version. |
| `watch` | Poll status at a bounded interval; `--once` is useful for automation. |

Use `--json` on commands that support it. `watch --json` emits one complete
JSON object per line (JSON Lines).

## JSON integration

The JSON contract is versioned with `schema_version: "1"`. A generic agent
workflow is:

1. Estimate the workload's VRAM requirement.
2. Run `gpu-guard check --requested-vram <estimate> --json`.
3. Start the workload only on `ALLOW`.
4. On `WARN`, tell the user or choose a bounded lower-resource strategy.
5. On `DENY` or `UNKNOWN`, wait, choose another device, or ask for an explicit
   human decision.

See [`docs/json-contract.md`](docs/json-contract.md) for fields and null
semantics, and [`examples/check_before_workload.py`](examples/check_before_workload.py)
for a vendor-neutral subprocess example.

## Configuration

Configuration is TOML. An explicit `--config` path has highest precedence,
then the documented per-user application location, then built-in defaults.
No recursive filesystem search is performed. Example:

```toml
schema_version = "1"
policy_version = "1"
warning_vram_percent = 80
max_vram_percent = 90
min_free_vram_mb = 2048
poll_interval_seconds = 2
utilization_warning_percent = 95

[priorities.low]
reserved_headroom_mb = 4096

[priorities.normal]
reserved_headroom_mb = 3072

[priorities.high]
reserved_headroom_mb = 2048

[priorities.critical]
reserved_headroom_mb = 1024
```

See [`docs/configuration.md`](docs/configuration.md) for validation and
precedence.

## Supported GPUs

NVIDIA is the first real adapter through NVML. Windows is the first-class
development platform; Linux works where the NVIDIA driver and NVML interface
are available. A no-GPU/driver-unavailable machine is a supported controlled
environment, not a simulated GPU.

## Privacy and security

`gpu-guard` has no account, analytics, cloud telemetry, file upload, remote
control, or process command-line collection by default. It does not enumerate,
collect, log, transmit, or persist environment variables. It may read the
standard `APPDATA` or `XDG_CONFIG_HOME` variable only to resolve the documented
local configuration path. Browser data, open files, sockets, and credentials
are not collected. Only the minimum process metadata needed for the display is
requested from the adapter. See [`SECURITY.md`](SECURITY.md) and
[`docs/privacy.md`](docs/privacy.md).

## Architecture

The policy engine accepts generic typed snapshots and does not import NVML.
The NVIDIA adapter translates vendor-specific values into those models. Output
adapters serialize the same contracts for humans and machines. The architecture
is intentionally small so another vendor adapter can be added without moving
policy logic into hardware code. See [`docs/architecture.md`](docs/architecture.md).

## Limitations

- v0.1.0 observes and decides; it does not reserve VRAM or enforce decisions.
- GPU process names and per-process memory can be unavailable because of driver
  support, permissions, or a process-exit race.
- Other vendors are not implemented.
- A decision is a point-in-time observation and cannot guarantee that another
  process will not allocate memory immediately afterward.

## Development

Create a project-local Python 3.11+ environment, install the editable package
with its development extras, and run:

```text
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m build
```

Use the same interpreter for all commands; do not rely on a machine-global
interpreter. The CI workflow runs without a physical GPU.

## Contributing, security, and roadmap

Read [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md), and
[`docs/roadmap.md`](docs/roadmap.md) before proposing changes. Public
publication and package upload are intentionally outside this local release
workflow.

## License

Apache-2.0. The patent grant and permissive redistribution terms are useful for
developer infrastructure; the rationale and dependency license review are
documented in [`docs/development.md`](docs/development.md).
