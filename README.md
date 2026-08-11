# Local GPU Resource Guard

Local GPU Resource Guard (`gpu-guard`) is an independent, local-first
developer utility for making deterministic, read-only safety decisions before
starting GPU workloads that compete for VRAM.

The v0.1.0 target is intentionally narrow: observe GPU telemetry, normalize it
into generic models, evaluate a documented policy, and return human-readable or
machine-readable results. It does not kill, suspend, throttle, reset, or
otherwise control processes.

## Project status

The repository is being implemented milestone by milestone toward the 0.1.0
local release candidate. The public command and JSON contract will be treated
as stable only after the release gate and regression suite have been completed.

## Planned scope

- NVIDIA NVML as the first real adapter.
- Hardware-independent policy evaluation with `ALLOW`, `WARN`, `DENY`, and
  `UNKNOWN` decisions.
- Multi-GPU selection and explicit device identifiers.
- Safe, minimal GPU process metadata (PID, name where available, GPU index,
  and GPU memory usage where available).
- Offline-capable operation after installation; no account or cloud service.

AMD and Intel adapters are not simulated. Their status will remain explicit
until an independently implemented and tested adapter exists.

## Development

Use the project-local Python environment described in the development
documentation. Do not rely on a machine-global interpreter when running tests,
lint, builds, or the CLI.

The project is Apache-2.0 licensed. See `SECURITY.md` and the documentation
under `docs/` for the privacy boundary and planned command contracts.
