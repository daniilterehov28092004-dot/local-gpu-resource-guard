# Development

## Layout

The source uses a `src/` layout. The main package is `gpu_guard`; the console
entry point is `gpu-guard`. Policy tests do not require an NVIDIA device.

## Checks

In a project-local Python 3.11+ environment:

```text
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m build
```

The project does not enable a mandatory type checker in v0.1.0; the dataclass
contracts and tests are the current type-safety baseline.

## Dependency rationale and licenses

Runtime dependencies are intentionally minimal:

- `nvidia-ml-py` provides the NVIDIA NVML binding, is authored by NVIDIA, and
  is distributed under a BSD license. See the [PyPI project page](https://pypi.org/project/nvidia-ml-py/).
- CLI parsing, TOML parsing, dataclasses, JSON, and policy evaluation use the
  Python standard library.

Development-only dependencies are `pytest` (MIT), `ruff` (MIT), `build` (MIT),
and their permissive transitive tooling dependencies. Their licenses can be
reviewed from the linked PyPI metadata before a release update.

The project uses Apache-2.0 because it is permissive for developer
infrastructure and includes an explicit patent grant. No dependency with an
unexpected copyleft obligation is required by the v0.1.0 runtime.

## Hardware-specific work

Keep adapter code read-only and vendor-specific. Normalize values into generic
models before calling policy. Never commit GPU UUIDs, hostnames, usernames,
process command lines, environment values, or raw debug logs.
