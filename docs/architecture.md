# Architecture

The v0.1.0 architecture follows one directional flow:

```text
adapter telemetry
      ↓
generic domain snapshot
      ↓
policy engine
      ↓
typed decision
      ↓
human or JSON output
```

## Boundaries

- `adapters/` owns vendor APIs, lifecycle, unit conversion, and expected
  driver/runtime errors.
- `domain/` owns typed models, enums, and deterministic policy. It does not
  import NVML or perform I/O.
- `config/` owns strict TOML parsing, defaults, validation, and documented
  discovery. It does not search recursively.
- `services/` coordinates adapters and policy and implements diagnostics/watch.
- `output/` maps typed results to the stable JSON contract or readable text.
- `cli.py` parses arguments and maps decisions/errors to exit codes.

The NVIDIA adapter is replaceable. A future adapter must return the same
`GpuDevice`, `GpuSnapshot`, and `GpuProcess` contracts and must not embed policy
decisions.

## Lifecycle

Commands create one adapter, initialize it, perform bounded reads, and call
`shutdown()` in a `finally` block. Shutdown is idempotent. Watch reuses one
initialized adapter for its polling lifetime and stops cleanly on Ctrl+C.

## Privacy boundary

The adapter requests only the process fields needed by the display. It does not
inspect command lines, environment variables, files, sockets, browser data, or
credentials. Unknown names and unavailable per-process memory remain explicit
null/unknown values.
