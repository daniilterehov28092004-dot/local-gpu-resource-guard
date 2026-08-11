# v0.1.0 release checklist

This checklist records the local release-candidate gate. A checked item is
verified in the repository or by the local evidence described below; it does
not imply that a remote service was contacted.

## Scope and implementation

- [x] Repository-only boundary respected.
- [x] Version is `0.1.0` and the package metadata is installable.
- [x] Deterministic policy engine implemented with stable reason codes.
- [x] NVIDIA NVML adapter implemented with controlled error handling.
- [x] No-GPU, unsupported-GPU, invalid-telemetry, and permission outcomes are
      explicit.
- [x] No workload launch, termination, throttling, overclocking, or other
      control action is implemented.
- [x] Codex integration remains intentionally out of scope for this release.

## CLI and contracts

- [x] `status`, `processes`, `check`, `doctor`, `config show`, `version`, and
      bounded `watch` commands are present.
- [x] Human output is readable without ANSI control sequences.
- [x] Human device/process display strings sanitize ANSI and C0 control input
      without mutating canonical JSON/domain values.
- [x] JSON output is deterministic, schema-versioned, and valid on expected
      error/no-GPU paths.
- [x] Parser-level malformed typed arguments return exit code 40 and valid
      JSON errors when `--json` is requested.
- [x] Exit codes `0/10/20/30/40/50` are documented and tested.
- [x] Configuration defaults, explicit paths, and CLI overrides are documented.
- [x] Invalid UTF-8 TOML is converted into a controlled configuration error.
- [x] The inert one-shot `check --poll-interval-seconds` option is not exposed.

## Quality and packaging

- [x] Test suite: 70 passed, 0 failed, 0 skipped, 0 xfailed.
- [x] Ruff lint check passed.
- [x] Ruff formatting check passed.
- [ ] Type checking — not configured in v0.1.0.
- [x] Wheel and source distribution built successfully.
- [x] Final wheel installed and smoke-tested in a fresh local virtual
      environment.
- [x] Generated build output is ignored and absent from the tracked release
      surface.

## Documentation and public hygiene

- [x] README, architecture, policy, CLI, configuration, JSON, exit-code,
      GPU-support, privacy, troubleshooting, development, roadmap, and
      dependency notes are present.
- [x] Security policy, contribution guidance, code of conduct, issue forms,
      pull-request template, Dependabot configuration, and CI workflow are
      present.
- [x] Concrete private-path/credential-pattern scan returned zero matches.
- [x] No real GPU identifiers or private host data are tracked.
- [x] Public release audit report is present.

## Owner-controlled actions still open

- [ ] Review and approve the local reports.
- [ ] Run/inspect remote CI if desired.
- [ ] Approve any future tag, package publication, or GitHub push separately.

The open owner actions are deliberate release controls, not local blockers.
