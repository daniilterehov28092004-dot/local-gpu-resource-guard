# Policy engine

The policy engine is pure Python domain code. It accepts a `GpuSnapshot`, a
`WorkloadRequest`, and a validated `PolicyConfig`; it performs no I/O and
returns a deterministic `PolicyDecision`.

## Units

All memory values in the public API are MiB (mebibytes), where 1 MiB is
1,048,576 bytes. The NVIDIA adapter floors byte values when converting to MiB.
Percentages are decimal percentages, not fractions.

## Evaluation order

1. Invalid policy configuration → `UNKNOWN / POLICY_CONFIGURATION_ERROR`.
2. Invalid request → `DENY / INVALID_REQUEST`.
3. Unsupported vendor → `UNKNOWN / UNSUPPORTED_GPU`.
4. Partial or unavailable telemetry → `UNKNOWN / TELEMETRY_UNAVAILABLE`.
5. Inconsistent telemetry → `UNKNOWN / INVALID_TELEMETRY`.
6. Memory use at or above `max_vram_percent` → `DENY / VRAM_HARD_LIMIT`.
7. Request that would leave less than the safe headroom → `DENY /
   INSUFFICIENT_REQUESTED_HEADROOM`.
8. Memory use at or above `warning_vram_percent` → `WARN /
   VRAM_WARNING_THRESHOLD`.
9. GPU utilization at or above `utilization_warning_percent` → `WARN /
   HIGH_GPU_UTILIZATION`.
10. Otherwise → `ALLOW / SUFFICIENT_HEADROOM`.

The safe headroom is:

```text
max(min_free_vram_mb, reserved_headroom_mb[priority])
```

The request fits when `free_vram_mb - requested_vram_mb` is greater than or
equal to that value. `CRITICAL` changes its reserved-headroom value only; it
never bypasses a hard limit.

## Boundary behavior

The comparison is inclusive. With defaults, 80.0% is warning and 90.0% is
hard deny. The test suite covers 79.9/80/80.1, 89.9/90/90.1, exact free
headroom, exact requested fit, zero requests, negative requests, missing
telemetry, and inconsistent memory.

## Stable reason codes

`SUFFICIENT_HEADROOM`, `VRAM_WARNING_THRESHOLD`, `VRAM_HARD_LIMIT`,
`INSUFFICIENT_REQUESTED_HEADROOM`, `HIGH_GPU_UTILIZATION`,
`TELEMETRY_UNAVAILABLE`, `UNSUPPORTED_GPU`, `DEVICE_NOT_FOUND`,
`INVALID_REQUEST`, `INVALID_TELEMETRY`, `POLICY_CONFIGURATION_ERROR`,
`NO_GPU`, `ADAPTER_UNAVAILABLE`, `PERMISSION_DENIED`, and
`PROCESS_UNAVAILABLE` are public machine identifiers.
