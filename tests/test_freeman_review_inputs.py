#!/usr/bin/env python3
"""Pin every input the freeman job passes to the agents-personas wrapper.

The wrapper supplies defaults for any input the caller omits. A default
change in a later agents-personas pin would change the review scope with no
caller edit. The job therefore states each Freeman option, and this test
fails when an input is added, dropped, or changed.
"""
import unittest

import yaml

from tests.test_quality_review_wiring import PINNED_COMMIT, WORKFLOW_PATH

EXPECTED_FREEMAN_INPUTS = {
    "personas_ref": PINNED_COMMIT,
    "pr_number": "${{ needs.resolve.outputs.pr_number }}",
    "base_sha": "${{ needs.resolve.outputs.base_sha }}",
    "head_sha": "${{ needs.resolve.outputs.head_sha }}",
    "head_repo_url": "${{ needs.resolve.outputs.head_repo_url }}",
    "head_repo_full_name": "${{ needs.resolve.outputs.head_repo_full_name }}",
    "fail_on_block": True,
    "critical_flows": "",
    "test_layout": "",
    "include_advisory": False,
}


class FreemanReviewInputsTest(unittest.TestCase):
    """Keep the freeman job inputs explicit and complete."""

    def test_freeman_inputs_exactly_pinned(self) -> None:
        workflow = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            workflow["jobs"]["freeman"]["with"], EXPECTED_FREEMAN_INPUTS)


if __name__ == "__main__":
    unittest.main()
