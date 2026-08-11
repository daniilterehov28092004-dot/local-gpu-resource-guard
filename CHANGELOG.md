# Changelog

All notable changes to this project are documented here.

## [0.1.0] - Local release candidate

### Added

- typed generic GPU, memory, utilization, process, workload, and decision
  contracts;
- deterministic VRAM policy with stable reason codes and priority reserves;
- strict TOML configuration with defaults, validation, documented discovery,
  and explicit CLI overrides;
- read-only NVIDIA NVML adapter with multi-GPU discovery, graceful driver and
  permission errors, and process-exit race handling;
- `status`, `processes`, `check`, `doctor`, `config show`, `version`, and
  bounded `watch` commands;
- versioned JSON contract and documented exit codes;
- fake-adapter tests, CI configuration, privacy/security documentation, and a
  vendor-neutral workload-check example.

### Release hardening

- parser-level typed-argument failures now use exit code 40 and the JSON error
  contract when requested;
- malformed invalid-UTF-8 TOML is converted into a controlled configuration
  error;
- invalid priorities are rejected before policy mapping, and human display
  strings are sanitized against terminal control sequences;
- the inert one-shot `check --poll-interval-seconds` option was removed.

### Security and privacy

- no process control, remote control, cloud backend, analytics, credential
  collection, environment collection, or command-line collection by default;
- no simulated AMD or Intel support.

## Unreleased

Future work is described in [`docs/roadmap.md`](docs/roadmap.md). It is not
part of the 0.1.0 release candidate.
