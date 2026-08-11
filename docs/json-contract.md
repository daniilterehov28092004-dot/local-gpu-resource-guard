# JSON contract

Every JSON response has `schema_version: "1"`, deterministic field names, and
valid JSON even for no-GPU and expected-error states. Unknown measurements are
`null`; values are never invented to make a decision look healthier.

Malformed typed command-line arguments are expected configuration/request
errors. When `--json` is present, the parser emits the same `status: "error"`
shape with `error.code: "CONFIGURATION_ERROR"` and exit code `40`; argparse
usage text is not mixed into the JSON document.

## Status

```json
{
  "schema_version": "1",
  "command": "status",
  "status": "ok",
  "devices": [
    {
      "index": 0,
      "uuid": null,
      "vendor": "nvidia",
      "name": "Example NVIDIA GPU",
      "telemetry_state": "available",
      "memory": {
        "total_mb": 12288,
        "used_mb": 6400,
        "free_mb": 5888
      },
      "utilization_percent": 42,
      "temperature_c": 55,
      "processes": []
    }
  ]
}
```

`status` is `no_gpu` when discovery returns no devices. An adapter or
configuration error uses `status: "error"` and an `error` object with stable
`code` and readable `message`.

## Check

`check` adds a `device` object (or `null`) and a `decision` object containing:

- `result`: `ALLOW`, `WARN`, `DENY`, or `UNKNOWN`;
- `reason_code`: one of the documented stable reason codes;
- `explanation`: safe human-readable text;
- `measurements`: current and post-request measurements, with `null` for
  unknown values;
- `thresholds`: the effective policy thresholds;
- `requested_workload`: requested MiB, priority, and optional label;
- `policy_version`: `"1"`.

No-GPU check responses use `status: "no_gpu"` and
`decision.reason_code: "NO_GPU"`.

## Processes and doctor

`processes` returns `processes` with `pid`, `name`, `gpu_index`, and
`memory_used_mb`. `doctor` returns `checks`, each with `name`, `status`, and
`message`. Doctor statuses are `VERIFIED`, `PARTIAL`, or `FAILED`.

Consumers must branch on fields, not on display wording or key order.
