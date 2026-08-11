# Dependency audit

The v0.1.0 runtime has one external dependency: `nvidia-ml-py`, the BSD-licensed
NVIDIA NVML Python binding. It is imported lazily by the adapter so a machine
without an NVIDIA driver still receives a controlled result. The binding is
not used by the policy engine.

The development extra contains `pytest`, `ruff`, and `build`; these are not
needed by installed end users. Before changing a dependency, review its
license, maintenance activity, Python-version compatibility, transitive
surface, and whether the standard library can replace it.

No package requires credentials, a cloud service, a private index, or a
post-install executable. CI installs only from the public package index and
does not use secrets.
