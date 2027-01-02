#!/usr/bin/env python3
"""Run the quality caller resolve script and check the Freeman skip scope.

The test executes the inline github-script code from quality-review-pr.yml
under Node against the shared fake GitHub API. The fake answers every check
run lookup with every check, whatever check name the script asks for. The
script itself must keep each persona to its own check name. Each case reads
the freeman_reviewed output. Only a Freeman verdict check from a GitHub
Actions suite that belongs to a workflow_run execution of
quality-review-pr.yml marks the head as reviewed.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_review_verdict_execution import (
    CALLER_SUITE,
    HEAD_SHA,
    NODE,
    NODE_RUNNER,
    TIMEOUT_SECONDS,
    build_check,
    build_fixture,
    read_resolve_script,
)

CALLER_PATH = ".github/workflows/quality-review-pr.yml"
FREEMAN_CHECK = "freeman / tests"
EULER_CHECK = "euler / quality"
CALLER_RUN = {"event": "workflow_run", "path": CALLER_PATH}


class FreemanSkipScopeTest(unittest.TestCase):
    """freeman_reviewed turns true only for a Freeman verdict from a caller run."""

    def setUp(self) -> None:
        # GitHub Actions sets CI. A CI runner without Node fails here instead
        # of reporting a green run with no skip coverage.
        if NODE is None and os.environ.get("CI"):
            self.fail("node is not installed on the CI runner. Install Node to run the skip scope tests.")
        if NODE is None:
            self.skipTest("node is not installed")
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.runner = self.workspace / "runner.js"
        self.runner.write_text(NODE_RUNNER, encoding="utf-8")

    def run_resolve(self, checks_by_name: dict, suite_runs: list) -> dict:
        """Run the resolve script and return its outputs.

        Each check takes the name of its key. The fake returns every check
        to every lookup.
        """
        checks = [dict(check, name=name)
                  for name, named_checks in checks_by_name.items()
                  for check in named_checks]
        fixture = build_fixture(checks, suite_runs)
        fixture_path = self.workspace / "fixture.json"
        fixture_path.write_text(json.dumps(fixture), encoding="utf-8")
        script_path = self.workspace / "script.js"
        script_path.write_text(
            read_resolve_script(CALLER_PATH, "resolve"), encoding="utf-8")
        result = subprocess.run(
            [NODE, str(self.runner), str(fixture_path), str(script_path)],
            capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "HEAD_SHA": HEAD_SHA},
            timeout=TIMEOUT_SECONDS, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        answer = json.loads(result.stdout)
        self.assertEqual(answer["failures"], [])
        return answer["outputs"]

    def assert_freeman_reviewed(self, checks: list, suite_runs: list,
                                expected: str) -> None:
        """Assert freeman_reviewed for Freeman checks and suite runs."""
        outputs = self.run_resolve({FREEMAN_CHECK: checks}, suite_runs)
        self.assertEqual(outputs["freeman_reviewed"], expected)

    def test_freeman_caller_verdict_reviewed(self) -> None:
        self.assert_freeman_reviewed([build_check()], [CALLER_RUN], "true")

    def test_freeman_ignores_euler_verdict(self) -> None:
        outputs = self.run_resolve({EULER_CHECK: [build_check()]}, [CALLER_RUN])
        self.assertEqual(outputs["already_reviewed"], "true")
        self.assertEqual(outputs["freeman_reviewed"], "false")

    def test_euler_ignores_freeman_verdict(self) -> None:
        outputs = self.run_resolve({FREEMAN_CHECK: [build_check()]}, [CALLER_RUN])
        self.assertEqual(outputs["already_reviewed"], "false")
        self.assertEqual(outputs["freeman_reviewed"], "true")

    def test_freeman_ignores_other_name(self) -> None:
        outputs = self.run_resolve({"other / check": [build_check()]}, [CALLER_RUN])
        self.assertEqual(outputs["already_reviewed"], "false")
        self.assertEqual(outputs["freeman_reviewed"], "false")

    def test_freeman_ignores_pull_request_suite(self) -> None:
        runs = [{"event": "pull_request", "path": CALLER_PATH}]
        self.assert_freeman_reviewed([build_check()], runs, "false")

    def test_freeman_ignores_other_workflow(self) -> None:
        runs = [{"event": "workflow_run", "path": ".github/workflows/spoof.yml"}]
        self.assert_freeman_reviewed([build_check()], runs, "false")

    def test_freeman_ignores_foreign_app(self) -> None:
        checks = [build_check(slug="other-app")]
        self.assert_freeman_reviewed(checks, [CALLER_RUN], "false")

    def test_freeman_ignores_non_verdict(self) -> None:
        checks = [build_check(title="review failed before a verdict")]
        self.assert_freeman_reviewed(checks, [CALLER_RUN], "false")

    def test_freeman_ignores_suiteless_check(self) -> None:
        self.assert_freeman_reviewed(
            [build_check(suite=None)], [CALLER_RUN], "false")

    def test_freeman_spoof_beside_caller(self) -> None:
        spoof = build_check(suite=CALLER_SUITE + 1)
        self.assert_freeman_reviewed(
            [spoof, build_check()], [CALLER_RUN], "true")

    def test_freeman_lone_spoof_ignored(self) -> None:
        spoof = build_check(suite=CALLER_SUITE + 1)
        self.assert_freeman_reviewed([spoof], [CALLER_RUN], "false")


if __name__ == "__main__":
    unittest.main()
