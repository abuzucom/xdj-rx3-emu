#!/usr/bin/env python3
"""Run the review callers' resolve scripts under Node with a fake GitHub API.

Each caller skips a review when a prior verdict check came from its own
workflow_run execution. The tests execute the inline github-script code from
quality-review-pr.yml and security-review-pr.yml against fixture API answers
and read the already_reviewed output. A spoofed check suite then fails the
test whenever the producer verification breaks.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tests.shard_guard_timeout import read_guard_timeout_seconds

REPO_ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
TIMEOUT_SECONDS = read_guard_timeout_seconds()
HEAD_SHA = "a" * 40
BASE_SHA = "b" * 40
OWNER = "example-owner"
REPOSITORY = "example-repository"
CALLER_SUITE = 11
CALLERS = (
    (".github/workflows/quality-review-pr.yml", "resolve", "euler / quality"),
    (".github/workflows/security-review-pr.yml", "resolve-pr", "foucault / security"),
)

# The runner wraps the step script in an async function, as github-script
# does, and passes fakes for github, context, and core.
NODE_RUNNER = """\
const fs = require("fs");
const fixture = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const script = fs.readFileSync(process.argv[3], "utf8");
const answer = (data) => Promise.resolve({ data });
const listRuns = (params) => params.check_suite_id
  ? answer({ workflow_runs: fixture.suites[String(params.check_suite_id)] || [] })
  : answer({ workflow_runs: fixture.runs });
const github = {
  rest: {
    pulls: { list: () => answer(fixture.pulls) },
    repos: { listPullRequestsAssociatedWithCommit: () => answer(fixture.pulls) },
    actions: { listWorkflowRunsForRepo: listRuns },
    checks: { listForRef: () => answer(fixture.checks) },
  },
  paginate: async (method, params) => {
    const { data } = await method(params);
    return Array.isArray(data) ? data : data.workflow_runs;
  },
};
const outputs = {};
const failures = [];
const core = {
  setOutput: (name, value) => { outputs[name] = value; },
  setFailed: (message) => { failures.push(message); },
};
const context = fixture.context;
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
new AsyncFunction("github", "context", "core", "process", script)(
  github, context, core, process,
).then(() => {
  process.stdout.write(JSON.stringify({ outputs, failures }));
}, (error) => {
  process.stderr.write(String(error && error.stack || error));
  process.exit(1);
});
"""


def read_resolve_script(path: str, job_name: str) -> str:
    """Return the github-script source of one caller's resolve step."""
    document = yaml.safe_load((REPO_ROOT / path).read_text(encoding="utf-8"))
    return document["jobs"][job_name]["steps"][0]["with"]["script"]


def build_check(title: str = "VERDICT: APPROVE", slug: str = "github-actions",
                suite: int | None = CALLER_SUITE) -> dict:
    """Return one completed check run fixture."""
    check = {"status": "completed", "app": {"slug": slug}, "output": {"title": title}}
    if suite is not None:
        check["check_suite"] = {"id": suite}
    return check


def build_fixture(checks: list, suite_runs: list) -> dict:
    """Return the API answers for one head revision with one open pull request."""
    pull = {
        "number": 7,
        "head": {"sha": HEAD_SHA, "repo": {"full_name": f"{OWNER}/{REPOSITORY}",
                                           "clone_url": "https://example.invalid/r.git"}},
        "base": {"sha": BASE_SHA, "repo": {"full_name": f"{OWNER}/{REPOSITORY}"}},
    }
    runs = [{"id": 1, "name": name, "head_sha": HEAD_SHA, "conclusion": "success"}
            for name in ("Convention Sync Check", "Immutable Compliance")]
    return {
        "pulls": [pull],
        "runs": runs,
        "checks": checks,
        "suites": {str(CALLER_SUITE): suite_runs},
        "context": {"repo": {"owner": OWNER, "repo": REPOSITORY},
                    "payload": {"workflow_run": {"head_sha": HEAD_SHA}}},
    }


@unittest.skipUnless(NODE, "node is not installed")
class ReviewVerdictExecutionTest(unittest.TestCase):
    """already_reviewed turns true only for a verdict from the caller itself."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.runner = self.workspace / "runner.js"
        self.runner.write_text(NODE_RUNNER, encoding="utf-8")

    def run_caller(self, path: str, job_name: str, fixture: dict) -> dict:
        """Run one caller script and return its outputs and failures."""
        fixture_path = self.workspace / "fixture.json"
        fixture_path.write_text(json.dumps(fixture), encoding="utf-8")
        script_path = self.workspace / "script.js"
        script_path.write_text(read_resolve_script(path, job_name), encoding="utf-8")
        result = subprocess.run(
            [NODE, str(self.runner), str(fixture_path), str(script_path)],
            capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "HEAD_SHA": HEAD_SHA}, timeout=TIMEOUT_SECONDS, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        answer = json.loads(result.stdout)
        self.assertEqual(answer["failures"], [])
        return answer["outputs"]

    def assert_reviewed(self, checks: list, suite_runs: list, expected: str) -> None:
        """Assert the already_reviewed output of every caller."""
        for path, job_name, check_name in CALLERS:
            with self.subTest(path=path):
                caller_runs = [dict(run, path=run.get("path", path)) for run in suite_runs]
                # Each check carries the caller's own check name.
                caller_checks = [dict(check, name=check_name) for check in checks]
                fixture = build_fixture(caller_checks, caller_runs)
                outputs = self.run_caller(path, job_name, fixture)
                self.assertEqual(outputs["already_reviewed"], expected)

    def test_caller_verdict_marks_reviewed(self) -> None:
        self.assert_reviewed([build_check()], [{"event": "workflow_run"}], "true")

    def test_pull_request_suite_ignored(self) -> None:
        self.assert_reviewed([build_check()], [{"event": "pull_request"}], "false")

    def test_other_workflow_path_ignored(self) -> None:
        runs = [{"event": "workflow_run", "path": ".github/workflows/spoof.yml"}]
        self.assert_reviewed([build_check()], runs, "false")

    def test_check_without_suite_ignored(self) -> None:
        self.assert_reviewed([build_check(suite=None)], [{"event": "workflow_run"}], "false")

    def test_foreign_app_check_ignored(self) -> None:
        self.assert_reviewed([build_check(slug="other-app")], [{"event": "workflow_run"}], "false")

    def test_non_verdict_title_ignored(self) -> None:
        checks = [build_check(title="review failed before a verdict")]
        self.assert_reviewed(checks, [{"event": "workflow_run"}], "false")

    def test_spoof_beside_caller_verdict(self) -> None:
        spoof = build_check(suite=CALLER_SUITE + 1)
        self.assert_reviewed([spoof, build_check()], [{"event": "workflow_run"}], "true")

    def test_euler_foreign_name_ignored(self) -> None:
        # The fake API returns every check to every lookup. Only the
        # resolve job's own name comparison rejects this check.
        path, job_name, _ = CALLERS[0]
        checks = [dict(build_check(), name="freeman / tests")]
        runs = [{"event": "workflow_run", "path": path}]
        outputs = self.run_caller(path, job_name, build_fixture(checks, runs))
        self.assertEqual(outputs["already_reviewed"], "false")


if __name__ == "__main__":
    unittest.main()
