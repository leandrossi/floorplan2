from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_independent_review.py"
WORKFLOW = ROOT / ".github" / "workflows" / "independent-review.yml"
DOCUMENTATION = ROOT / "docs" / "INDEPENDENT_REVIEW_GATE.md"
SPEC = importlib.util.spec_from_file_location("validate_independent_review", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

HEAD = "a" * 40
OLD = "b" * 40


def event(author: str = "author") -> dict:
    return {
        "pull_request": {
            "number": 17,
            "head": {"sha": HEAD},
            "user": {"login": author},
        }
    }


def review(login: str, state: str, commit_id: str | None = HEAD, review_id: int = 1) -> dict:
    return {
        "id": review_id,
        "user": {"login": login, "type": "User"},
        "state": state,
        "commit_id": commit_id,
        "submitted_at": f"2026-08-10T00:00:{review_id:02d}Z",
    }


class EvaluateTests(unittest.TestCase):
    def test_current_head_approval_from_other_login_passes(self) -> None:
        result = MODULE.evaluate(event(), [review("reviewer", "APPROVED")])
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["counts"]["eligible_current_head_approvals"], 1)

    def test_author_approval_fails(self) -> None:
        result = MODULE.evaluate(event(), [review("AUTHOR", "APPROVED")])
        self.assertEqual(result["status"], "fail")
        self.assertEqual(len(result["author_reviews"]), 1)

    def test_stale_approval_fails(self) -> None:
        result = MODULE.evaluate(event(), [review("reviewer", "APPROVED", OLD)])
        self.assertEqual(result["status"], "fail")
        self.assertEqual(len(result["stale_approvals"]), 1)

    def test_later_changes_requested_overrides_approval(self) -> None:
        reviews = [
            review("reviewer", "APPROVED", HEAD, 1),
            review("reviewer", "CHANGES_REQUESTED", HEAD, 2),
        ]
        result = MODULE.evaluate(event(), reviews)
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["non_approvals"][0]["state"], "CHANGES_REQUESTED")

    def test_later_current_approval_overrides_changes_requested(self) -> None:
        reviews = [
            review("reviewer", "CHANGES_REQUESTED", HEAD, 1),
            review("reviewer", "APPROVED", HEAD, 2),
        ]
        self.assertEqual(MODULE.evaluate(event(), reviews)["status"], "pass")

    def test_other_reviewers_changes_requested_blocks_valid_approval(self) -> None:
        reviews = [
            review("approver", "APPROVED", HEAD, 1),
            review("blocker", "CHANGES_REQUESTED", HEAD, 2),
        ]
        result = MODULE.evaluate(event(), reviews)
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["blocking_changes_requested"][0]["login"], "blocker")

    def test_other_reviewers_dismissed_record_does_not_block_valid_approval(self) -> None:
        reviews = [
            review("approver", "APPROVED", HEAD, 1),
            review("former", "DISMISSED", HEAD, 2),
        ]
        self.assertEqual(MODULE.evaluate(event(), reviews)["status"], "pass")

    def test_dismissed_review_fails(self) -> None:
        reviews = [
            review("reviewer", "APPROVED", HEAD, 1),
            review("reviewer", "DISMISSED", HEAD, 2),
        ]
        self.assertEqual(MODULE.evaluate(event(), reviews)["status"], "fail")

    def test_comment_after_approval_does_not_erase_approval(self) -> None:
        reviews = [
            review("reviewer", "APPROVED", HEAD, 1),
            review("reviewer", "COMMENTED", HEAD, 2),
        ]
        result = MODULE.evaluate(event(), reviews)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["counts"]["ignored_comment_or_pending_reviews"], 1)

    def test_malformed_event_raises_controlled_error(self) -> None:
        with self.assertRaises(MODULE.GateError):
            MODULE.evaluate({"pull_request": {}}, [])

    def test_malformed_review_raises_controlled_error(self) -> None:
        with self.assertRaises(MODULE.GateError):
            MODULE.evaluate(event(), [{"state": "APPROVED"}])


class CliTests(unittest.TestCase):
    def test_cli_exit_codes_and_machine_readable_reports(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            event_path = root / "event.json"
            reviews_path = root / "reviews.json"
            output = root / "report.json"
            event_path.write_text(json.dumps(event()), encoding="utf-8")

            reviews_path.write_text(
                json.dumps([review("reviewer", "APPROVED")]), encoding="utf-8"
            )
            passed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--event",
                    str(event_path),
                    "--reviews",
                    str(reviews_path),
                    "--output",
                    str(output),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(passed.returncode, 0)
            self.assertEqual(json.loads(output.read_text())["status"], "pass")

            reviews_path.write_text(json.dumps([]), encoding="utf-8")
            failed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--event",
                    str(event_path),
                    "--reviews",
                    str(reviews_path),
                    "--output",
                    str(output),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(failed.returncode, 2)
            self.assertEqual(json.loads(output.read_text())["status"], "fail")

    def test_cli_operational_error_is_controlled_and_does_not_echo_token(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            event_path = root / "event.json"
            reviews_path = root / "reviews.json"
            output = root / "report.json"
            event_path.write_text(json.dumps(event()), encoding="utf-8")
            reviews_path.write_text("not json", encoding="utf-8")
            completed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--event",
                    str(event_path),
                    "--reviews",
                    str(reviews_path),
                    "--output",
                    str(output),
                ],
                check=False,
                capture_output=True,
                text=True,
                env={"GITHUB_TOKEN": "fixture-secret-that-must-not-appear"},
            )
            self.assertEqual(completed.returncode, 3)
            combined = completed.stdout + completed.stderr + output.read_text()
            self.assertNotIn("fixture-secret-that-must-not-appear", combined)
            self.assertEqual(json.loads(output.read_text())["status"], "error")


class RepositoryContractTests(unittest.TestCase):
    def test_workflow_has_required_events_and_stable_check_name(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("pull_request_target:", workflow)
        self.assertIn("types: [opened, synchronize, reopened, ready_for_review]", workflow)
        self.assertIn("pull_request_review:", workflow)
        self.assertIn("types: [submitted, dismissed]", workflow)
        self.assertIn("name: independent-review", workflow)

    def test_workflow_is_read_only_and_publishes_report_on_failure(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("contents: read", workflow)
        self.assertIn("pull-requests: read", workflow)
        self.assertNotIn("permissions: write", workflow)
        self.assertNotIn("write-all", workflow)
        self.assertIn("if: always()", workflow)
        self.assertIn("independent-review-gate.json", workflow)

    def test_workflow_executes_only_trusted_base_code(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("ref: ${{ github.event.pull_request.base.sha }}", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertNotIn("github.event.pull_request.head", workflow)
        self.assertNotRegex(workflow, r"uses: actions/[^@\s]+@v\d")

    def test_documentation_names_activation_and_safe_rollback_order(self) -> None:
        documentation = DOCUMENTATION.read_text(encoding="utf-8")
        self.assertIn("require the `independent-review` status check", documentation)
        self.assertIn(
            "Remove `independent-review` from required status checks before removing the workflow",
            documentation,
        )


if __name__ == "__main__":
    unittest.main()
