## Summary

Describe the user-visible behavior and why it belongs in the project.

## Safety and privacy

- [ ] No credentials, private paths, command lines, environment values, or raw private logs are included.
- [ ] No process termination, driver changes, registry changes, privileged operations, or remote control were added.
- [ ] Adapter code remains policy-free and policy code remains hardware-independent.

## Validation

- [ ] `python -m pytest -q`
- [ ] `python -m ruff check .`
- [ ] `python -m ruff format --check .`
- [ ] `python -m build`
- [ ] Documentation and JSON/exit-code contracts were updated if behavior changed.

## Limitations

List any hardware-specific, platform-specific, or intentionally unverified behavior.
