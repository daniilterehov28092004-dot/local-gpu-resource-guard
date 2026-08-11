# Public release audit

Status: **VERIFIED for a local release candidate**

This audit covers only the `local-gpu-resource-guard` repository. It does not
inspect parent directories, user profiles, private runtimes, or unrelated
workspaces. No GitHub operation, remote CI run, or publication was performed.

The post-review hardening pass closed the parser error, invalid-priority,
invalid-UTF-8, terminal-control, privacy-wording, and inert-poll-option
findings without changing the requested product scope. The local regression
suite now reports 70 passed tests.

## Repository hygiene

| Check | Result |
| --- | --- |
| Branch | `main` |
| Version | `0.1.0` |
| Tracked files at final handoff | 59 |
| Tracked binary/archive candidates | 0 |
| Tracked generated/build candidates | 0 |
| Concrete private-path/credential-pattern matches | 0 |
| Uncommitted tracked changes | 0 |
| Public push | Not performed |

The tracked-file inventory contains source, tests, documentation, examples,
packaging metadata, and GitHub workflow/templates only. Build outputs,
virtual environments, caches, and temporary fresh-install directories are
ignored and were not included in the release surface. Wheel and source
distribution builds were verified before their generated directories were
cleaned from the working tree.

## Privacy and secret scan

The repository was scanned for concrete local paths, usernames, common API-key
forms, private-key headers, bearer values, and assignment-style credential
values. The scan returned no matches. The repository does contain intentional
policy language about credentials, tokens, process IDs, UUIDs, and privacy;
those occurrences are documentation, ignore rules, schema fields, or code
that explicitly prevents sensitive data from being emitted. No real GPU UUID,
hostname, username, or process listing was written to a tracked file.

This is a bounded pattern scan, not a guarantee that an arbitrary future
secret cannot be introduced. Reviewers should repeat it for every new release.

## Release-surface review

- The runtime dependency is the public `nvidia-ml-py` NVML binding; it is
  imported lazily and does not require credentials or a cloud service.
- The policy engine is hardware-independent and has no process-control,
  launch, termination, overclocking, or persistence side effects.
- JSON output has a stable `schema_version` and explicit unknown/error states.
- CLI exit codes are documented and stable for machine consumers, including
  malformed typed arguments mapped to configuration exit code 40.
- Invalid UTF-8 configuration, malformed priorities, and terminal-control
  display input have explicit regression coverage.
- The README, security policy, contribution guidance, code of conduct,
  configuration, JSON contract, architecture, troubleshooting, and release
  notes are present.
- CI is configured for Ubuntu and Windows across Python 3.11--3.13. Remote
  execution remains intentionally unverified in this local-only handoff.

## Audit conclusion

The repository is suitable for owner review as a public local release
candidate after the targeted hardening pass. Publication, remote CI approval,
and any push remain owner actions.
