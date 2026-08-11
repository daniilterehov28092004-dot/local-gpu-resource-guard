# Contributing

Thank you for helping improve Local GPU Resource Guard. The project is small
by design: changes should make the observation, normalization, policy, decision,
or output contract clearer and safer.

## Before opening a change

- Keep the implementation independent of unrelated private systems.
- Do not add telemetry upload, credentials, command-line collection, process
  control, driver changes, or privileged operations.
- Keep policy code hardware-independent and adapter code policy-free.
- Add a regression test for every bug fix.
- Update the relevant public contract documentation when behavior changes.

## Local checks

Use a project-local Python 3.11+ environment:

```text
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m build
```

The test suite uses fake adapters and does not require a physical GPU. A
read-only NVIDIA smoke test may be run manually, but must never be a required
test or commit machine-identifying output.

## Commit guidance

Prefer a small number of coherent commits, for example:

- `feat: add deterministic gpu policy engine`
- `feat: add NVIDIA NVML adapter`
- `fix: handle process exit race`
- `docs: clarify JSON contract`

Keep generated build output, local environments, caches, and logs untracked.

## Pull requests

Describe the user-visible behavior, test commands, and any hardware-specific
limitations. Do not include private paths, credentials, process command lines,
or raw debug logs. A PR is not permission to publish a release or upload a
package.
