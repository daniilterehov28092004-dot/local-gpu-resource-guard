# Privacy

Local GPU Resource Guard is designed for local observation only.

| Boundary | v0.1.0 behavior |
| --- | --- |
| Analytics | None |
| Cloud telemetry | None |
| Account | None required |
| File upload | None |
| Remote control | None |
| Environment variables | Not collected by the application |
| Process command lines | Not collected by default |
| Browser data, open files, sockets | Not collected |
| Credentials | Not collected |

The process view contains only PID, GPU index, a bounded process name when
safely returned by NVML, and per-process GPU memory when available. Missing
values remain explicit unknown/null values. Debug output is bounded and should
not be copied into public reports if it contains machine-specific details.
