# CLI reference

The executable is `gpu-guard`. All commands avoid raw tracebacks for expected
hardware and configuration conditions.

## Commands

```text
gpu-guard status [--gpu INDEX] [--json]
gpu-guard processes [--gpu INDEX] [--json]
gpu-guard check --requested-vram MIB [--priority low|normal|high|critical]
                 [--gpu INDEX] [--config PATH] [--json]
gpu-guard doctor [--config PATH] [--json]
gpu-guard config show [--config PATH] [--json]
gpu-guard version [--json]
gpu-guard watch [--gpu INDEX] [--interval SECONDS] [--once] [--json]
```

`check` selects GPU 0 by default. `status` and `processes` show all devices by
default. An index is validated against discovered devices; an index is not
silently remapped.

## Human output

Human output contains device name, normalized memory, utilization, process
count, decision result, reason code, and a concise explanation. It contains no
ANSI control sequences, full command lines, environment values, or secrets.

## JSON output

Use `--json` for a single JSON document. `watch --json` emits JSON Lines: each
poll is a standalone document. See [`json-contract.md`](json-contract.md).
