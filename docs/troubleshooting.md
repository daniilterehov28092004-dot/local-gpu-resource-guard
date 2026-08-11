# Troubleshooting

## `ADAPTER_UNAVAILABLE` or no GPU

Run `gpu-guard doctor --json`. Confirm that an NVIDIA driver is installed and
that NVML is available to the current user. A machine without an NVIDIA GPU is
an expected controlled environment; policy results remain `UNKNOWN` rather
than pretending that the GPU is safe.

## `PERMISSION_DENIED`

Some driver metrics and process details require permissions. The tool does not
request elevation or inspect unrelated process data. Retry with the normal
permissions appropriate for the local driver, or accept an `UNKNOWN` result.

## `TELEMETRY_UNAVAILABLE` or `INVALID_TELEMETRY`

Check driver health and transient device state. A process can exit between
enumeration calls; the adapter treats that race as an unavailable detail.

## Configuration errors

Use `gpu-guard config show --config /path/to/project/config.toml` to validate a
specific file. Check the schema version, numeric ranges, and priority table.
The loader does not search arbitrary files.

## Watch behavior

`watch` sleeps between polls and handles Ctrl+C. Use `watch --once --json` for
a single machine-readable smoke poll. The minimum interval is 0.1 seconds to
avoid an accidental busy loop.
