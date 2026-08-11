# GPU support

## NVIDIA

NVIDIA is the first implemented adapter. It uses NVML through the permissively
licensed `nvidia-ml-py` binding and reports device identity, memory, utilization,
temperature when available, compute/graphics process PIDs, process names when
NVML can provide them, and per-process GPU memory when available.

The adapter handles missing libraries/drivers, no devices, permissions,
unsupported metrics, multiple devices, MIG-dependent limitations, and process
exit races as controlled states.

## Other vendors

AMD and Intel are architecture-ready only. The project does not simulate their
telemetry and reports `UNSUPPORTED_GPU` when such a snapshot is supplied to the
policy engine.

## Hardware smoke tests

The automated suite uses a fake adapter and never requires a physical GPU. A
local read-only smoke test may be run where NVML is safely available. Hardware
model names, UUIDs, and process metadata must not be committed or copied into
public documentation.
