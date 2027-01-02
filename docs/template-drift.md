# Template drift

This file records local differences from the `abuzucom/agents` template.
The template revision is `122dbc77eb2f087285ae5fbed471e8c2a13a8ca0` (v2.92.0).

## Taken

Everything that the sections below do not list. That includes the policy with
its copies, `scripts/`, `hooks/`, `skills/`, `tests/`, `broker/`,
`integrations/pi/`, the client settings, and five policy workflows.

## Declined

- `release.yml`, `policy-size-report.yml`, `scripts/release.py`, and
  `hooks/workflow-scripts.local.txt`. These files serve the source repository.
- `docs/agent-policy/source-orientation.md`, `docs/gate-threat-model.md`,
  `docs/review-read-check-coverage.md`, `docs/codeql-triage.md`,
  `policy-digests.json`, `DRIFT.md`, and `adopters/`.
- `LICENSE`, `SECURITY.md`, `CHANGELOG.md`, `README.md`, and the `.github`
  templates as copies. A license needs its own decision.
- The test modules that read a declined file: `test_release_*`,
  `test_policy_size_report_*`,
  `test_policy_marker_names`, `test_head_sha_guard_execution`,
  `test_sha256_head_sha_wiring`, and `test_source_publishing_scripts`.

## Current drift

- `sync-check.yml` installs `requirements-viewer.txt` in the test jobs.
- `Makefile`, `sync-check.yml`, and `scripts/check_agent_prose_gate.py` name
  the prose files of this repository.
- `.gitattributes`, `.claudeignore`, `.editorconfig`, and `.gitignore` hold
  the local entries after the template entries.
- `hook-coverage-baseline.json` drops one template entry,
  `block_destructive_powershell.py::_interpreter_verdict`. The tests here
  reach that statement.
- The review callers pin `abuzucom/agents-personas` v1.19.1 at
  `e66cbfd223eecf1172cb9bcefe9e4f8038acb631`.
  The template pins 1.6.2.
- `.pre-commit-config.yaml` keeps the Ruff hooks.

## Records from earlier updates

These records predate v2.92.0. Git history holds the full earlier file.
The release replaced every template file that these records call changed.

Every taken file not listed here matches its source byte for byte.

- `docs/project-orientation.md` points to `docs/development.md`. The assembled
  policy has about 220 bytes free under its intended 64 KiB cap. The
  orientation detail lives in `docs/development.md`. The synchronized copies
  differ from the template because the orientation differs.
- `.claudeignore` drops the JavaScript entries and adds the firmware paths
  from `.gitignore`.
- `.gitattributes` adds `eol=lf` for `*.sh`, `*.py`, `*.c`, and `*.conf`.
  WSL runs those files from a Windows checkout.
- `.pre-commit-config.yaml` runs the agents local hooks, then the rough Ruff
  hooks.
- `Makefile` names this repository's prose in `PROSE_FILES`. The hedging
  check skips `README.md`. That file carries upstream prose.
- `.github/workflows/sync-check.yml` names this repository's prose files and
  drops the AgentLint step.
- `scripts/check_agent_prose_gate.py` sets `TARGET_FILES` to the
  `sync-check.yml` list. The template test requires the two lists to match.
- `ruff.toml` sets `target-version = "py311"` and excludes `ci/`, `hooks/`,
  `tests/`, `tools/`, and the agents scripts. Those copies stay byte-identical
  with the sources. The rough block tier reports 168 findings in the copies.
- `hook-coverage-baseline.json` is the template file without that one entry.
  The remaining files under `hooks/` match the template except
  for the differences listed below.
- `hooks/block_destructive_powershell.py` returns established deny verdicts
  before running later filesystem checks. This avoids resolving remote UNC
  paths after another policy check has already blocked the command.
- `hooks/_gate_core.py` checks UNC paths lexically. The path checks avoid
  filesystem resolution against remote shares.

### Environment limitations

Sixteen template tests fail in the Claude Code cloud sandbox and in the
`abuzucom/agents` repository run in the same sandbox. The causes are the
injected Git proxy configuration and the root user. The failing suites are
`test_trusted_git_hardening`, `test_trusted_git_proxy`, and
`test_trusted_gh_failure_classification`, plus
`test_malformed_environment_config_vector_fails_closed` and
`test_match_carries_effective_git_context`. The full suite passed on the
GitHub-hosted Windows and macOS test jobs and the Linux hook coverage run.

### License boundary

The repository carries a split license.

Files inherited from the upstream fork stay MIT under `LICENSE`: `LICENSE`,
`README.md`, `.gitignore`, everything under `wsl/`, and everything under
`docs/screenshots/`. Later edits keep those files under MIT.

Every other path carries BSD-3-Clause, copyright ABUZUCOM LLC, under
`LICENSE.BSD-3-Clause`. The copied agents, foucault, euler, and rough material
keeps its BSD-3-Clause notice and conditions through that file.
