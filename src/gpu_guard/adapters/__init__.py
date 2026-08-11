"""Hardware adapter implementations."""

from .base import AdapterHealth, GpuAdapter
from .nvidia_nvml import NvidiaNvmlAdapter

__all__ = ["AdapterHealth", "GpuAdapter", "NvidiaNvmlAdapter"]
