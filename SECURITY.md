# Security policy

Local GPU Resource Guard is an observe-and-decide utility. Version 0.1.0 does
not kill or suspend processes, reset a GPU, change drivers, change the registry,
modify firewall or power settings, overclock, undervolt, or expose a remote
control endpoint.

## Data boundary

The application is local-first and does not require an account or network
service after installation. It performs no analytics, cloud telemetry upload,
file upload, or remote control. It does not enumerate, collect, log, transmit,
or persist environment variables. It may read `APPDATA` or `XDG_CONFIG_HOME`
solely to resolve the documented local configuration path. It does not collect
full process command lines, browser information, open files, sockets, process
memory, credentials, or unrelated filesystem contents.

Process discovery is limited to PID, GPU index, a safely obtained process name
when available, and per-process GPU memory when the driver reports it. A race
between enumeration and name lookup is represented as `UNKNOWN_NAME` or an
unavailable memory value.

## Safe defaults

- Hardware telemetry is treated as unknown when required measurements are
  missing or inconsistent.
- Invalid requests are denied.
- `CRITICAL` priority does not bypass hard VRAM limits.
- Watch polling has a bounded minimum interval and cleans up the adapter on
  Ctrl+C.
- v0.1.0 has no arbitrary process enforcement.

## Reporting a vulnerability

Do not paste credentials, private logs, command lines, or personal data into a
public issue. Use the repository's private security-advisory channel when this
project is published, or provide a minimal reproducible description to the
project owner through an approved private channel. Include the affected
version, operating system, safe reproduction steps, and impact.

Security fixes should include a regression test and an update to this document
when the public behavior or privacy boundary changes.
