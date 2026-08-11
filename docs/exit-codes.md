# Exit codes

| Code | Meaning | Typical response |
| ---: | --- | --- |
| `0` | Success / `ALLOW` | The command completed; a check found sufficient headroom. |
| `10` | `WARN` | The request fits but a warning threshold was reached. |
| `20` | `DENY` | Hard VRAM limit or requested headroom would be exceeded. |
| `30` | Environment unavailable | No GPU, unsupported adapter, unavailable telemetry, or invalid device selection. |
| `40` | Configuration/request error | Invalid request, malformed typed CLI input, or invalid configuration. |
| `50` | Internal failure | Unexpected failure; use `--debug` only for local diagnosis. |

Machine consumers should use both the JSON fields and the exit code. A
non-zero code is not permission to launch a workload.
