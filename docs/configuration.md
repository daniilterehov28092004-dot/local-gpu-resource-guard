# Configuration

Configuration is UTF-8 TOML with `schema_version = "1"` and
`policy_version = "1"`.

## Precedence

1. An explicit `--config PATH` argument.
2. One documented per-user path:
   - Windows: `%APPDATA%/gpu-guard/config.toml`.
   - Linux/other POSIX: `$XDG_CONFIG_HOME/gpu-guard/config.toml`, or
     `~/.config/gpu-guard/config.toml` when `XDG_CONFIG_HOME` is unset.
3. Built-in defaults when no documented file exists.

The loader never performs a recursive search or reads arbitrary files looking
for a configuration.

## Keys and defaults

| Key | Default | Validation |
| --- | ---: | --- |
| `schema_version` | `"1"` | must be `"1"` |
| `policy_version` | `"1"` | must be `"1"` |
| `warning_vram_percent` | `80.0` | finite, greater than 0, less than 100 |
| `max_vram_percent` | `90.0` | finite, greater than warning, at most 100 |
| `min_free_vram_mb` | `2048` | non-negative integer |
| `poll_interval_seconds` | `2.0` | finite, 0.1–3600 seconds |
| `utilization_warning_percent` | `95.0` | finite, 0–100 |

Priority tables contain one `reserved_headroom_mb` non-negative integer. The
defaults are low 4096, normal 3072, high 2048, and critical 1024 MiB.

## CLI overrides

`check` can override warning percent, hard percent, minimum free memory, poll
interval, and utilization warning for that invocation. `watch --interval`
overrides the poll interval for that invocation. Overrides are validated after
they are merged and do not rewrite the TOML file.

Malformed TOML, unknown keys, unknown priorities, wrong types, and invalid
threshold relationships produce a readable configuration error and exit code
40.
