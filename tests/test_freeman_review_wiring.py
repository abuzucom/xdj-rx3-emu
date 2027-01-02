#!/usr/bin/env python3
"""Cover the freeman pull request test review wiring."""
import re
import unittest

import yaml

from tests.test_quality_review_wiring import (
    PINNED_COMMIT,
    RESOLVED_INPUTS,
    REVIEW_PERMISSIONS,
    WORKFLOW_PATH,
)

REUSABLE_WORKFLOW = (
    "abuzucom/agents-personas/.github/workflows/freeman-tests-review.yml"
)
CHECK_NAME = "freeman / tests"
FULL_SHA = re.compile(r"[0-9a-f]{40}")
UPSTREAM_GATES = (
    "needs.resolve.outputs.found == 'true'",
    "needs.resolve.outputs.tests_passed == 'true'",
    "needs.resolve.outputs.compliance_passed == 'true'",
    "needs.resolve.outputs.freeman_reviewed == 'false'",
)


class FreemanReviewWiringTest(unittest.TestCase):
    """Keep the freeman job pinned, gated, and run on every pull request."""

    def setUp(self):
        self.text = WORKFLOW_PATH.read_text(encoding="utf-8")
        self.workflow = yaml.safe_load(self.text)
        self.jobs = self.workflow["jobs"]
        self.script = self.jobs["resolve"]["steps"][0]["with"]["script"]

    def test_freeman_job_exists(self):
        self.assertIn("freeman", self.jobs)
        self.assertEqual(self.jobs["freeman"]["needs"], "resolve")

    def test_freeman_job_single_commit_pin(self):
        freeman_job = self.jobs["freeman"]
        self.assertEqual(
            freeman_job["uses"], f"{REUSABLE_WORKFLOW}@{PINNED_COMMIT}")
        self.assertEqual(freeman_job["with"]["personas_ref"], PINNED_COMMIT)
        self.assertTrue(FULL_SHA.fullmatch(PINNED_COMMIT))

    def test_freeman_waits_for_upstream(self):
        freeman_if = self.jobs["freeman"]["if"]
        for gate in UPSTREAM_GATES:
            self.assertIn(gate, freeman_if)

    def test_freeman_skips_reviewed_head(self):
        self.assertIn(f"check_name: '{CHECK_NAME}'", self.script)
        self.assertIn("core.setOutput('freeman_reviewed'", self.script)
        outputs = self.jobs["resolve"]["outputs"]
        self.assertEqual(
            outputs["freeman_reviewed"],
            "${{ steps.pr.outputs.freeman_reviewed }}",
        )

    def test_freeman_reviews_every_path(self):
        # Freeman reviews tests. A path filter or exclusion would skip the
        # pull requests the review exists for.
        freeman_with = self.jobs["freeman"]["with"]
        self.assertNotIn("paths", freeman_with)
        self.assertNotIn("exclude_paths", freeman_with)

    def test_freeman_passes_resolved_pull(self):
        freeman_with = self.jobs["freeman"]["with"]
        for name in RESOLVED_INPUTS:
            self.assertEqual(
                freeman_with[name],
                f"${{{{ needs.resolve.outputs.{name} }}}}",
            )

    def test_freeman_job_fails_closed(self):
        self.assertIs(self.jobs["freeman"]["with"]["fail_on_block"], True)

    def test_freeman_job_secret_mapping(self):
        self.assertEqual(
            self.jobs["freeman"]["secrets"],
            {"MODEL_API_KEY": "${{ secrets.OLLAMA_API_KEY }}"},
        )

    def test_freeman_job_least_privilege(self):
        self.assertEqual(
            self.jobs["freeman"]["permissions"], REVIEW_PERMISSIONS)


if __name__ == "__main__":
    unittest.main()
