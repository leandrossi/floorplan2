from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_rollback_evidence.py"
WORKFLOW = ROOT / ".github" / "workflows" / "rollback-evidence.yml"
TEMPLATE = ROOT / ".github" / "PULL_REQUEST_TEMPLATE" / "release-ready.md"
DOCUMENTATION = ROOT / "docs" / "ROLLBACK_EVIDENCE_GATE.md"
SPEC = importlib.util.spec_from_file_location("rollback_gate", SCRIPT)
assert SPEC and SPEC.loader
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)

HEAD = "a" * 40


def evidence(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "schema_version": 1,
        "strategy": "rollback",
        "trigger": "The new health check fails for three consecutive probes.",
        "procedure": ["Revert commit abcdef1 through the protected pull-request path."],
        "validation": ["Confirm health and one authenticated smoke request return HTTP 200."],
        "owner": "platform-on-call",
        "data_impact": "No schema changes; queued requests can be retried safely.",
        "recovery_objective": "Restore healthy service within 15 minutes.",
    }
    value.update(overrides)
    return value


def body(value: object | None = None) -> str:
    payload = evidence() if value is None else value
    return "## Rollback\n\n```rollback-evidence\n" + json.dumps(payload) + "\n```\n"


def event(pr_body: str | None = None, **overrides: object) -> dict[str, object]:
    pr: dict[str, object] = {
        "number": 7,
        "draft": False,
        "body": body() if pr_body is None else pr_body,
        "user": {"login": "author"},
        "head": {"sha": HEAD},
    }
    pr.update(overrides)
    return {"number": 7, "pull_request": pr}


class EvaluateTests(unittest.TestCase):
    def test_valid_rollback_passes(self) -> None:
        self.assertEqual(gate.evaluate(event())["status"], "pass")

    def test_valid_recovery_passes(self) -> None:
        result = gate.evaluate(event(body(evidence(strategy="recovery"))))
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["evidence"]["strategy"], "recovery")

    def test_draft_is_exempt(self) -> None:
        self.assertEqual(gate.evaluate(event("", draft=True))["status"], "pass")

    def test_missing_block_fails_policy(self) -> None:
        self.assertEqual(gate.evaluate(event("No rollback supplied"))["status"], "fail")

    def test_duplicate_blocks_fail_policy(self) -> None:
        self.assertEqual(gate.evaluate(event(body() + body()))["status"], "fail")

    def test_invalid_block_json_fails_policy(self) -> None:
        self.assertEqual(gate.evaluate(event("```rollback-evidence\n{bad\n```"))["status"], "fail")

    def test_unknown_and_missing_keys_fail_policy(self) -> None:
        extra = evidence(extra="no")
        missing = evidence()
        del missing["owner"]
        self.assertEqual(gate.evaluate(event(body(extra)))["status"], "fail")
        self.assertEqual(gate.evaluate(event(body(missing)))["status"], "fail")

    def test_wrong_schema_or_strategy_fails_policy(self) -> None:
        for value in (evidence(schema_version=True), evidence(schema_version=2), evidence(strategy="skip")):
            with self.subTest(value=value):
                self.assertEqual(gate.evaluate(event(body(value)))["status"], "fail")

    def test_empty_action_lists_fail_policy(self) -> None:
        self.assertEqual(gate.evaluate(event(body(evidence(procedure=[]))))["status"], "fail")
        self.assertEqual(gate.evaluate(event(body(evidence(validation=[]))))["status"], "fail")

    def test_placeholder_values_fail_policy(self) -> None:
        cases = [
            evidence(trigger="TODO"),
            evidence(procedure=["Describe the first exact action."]),
            evidence(validation=["Explain how to validate service."]),
            evidence(owner="Name the owner"),
            evidence(data_impact="Unknown"),
            evidence(recovery_objective="State the target time."),
            evidence(trigger="Rollback is TBD after release monitoring."),
            evidence(validation=["Run placeholder checks before declaring recovery complete."]),
            evidence(owner="Unknown owner for now"),
            evidence(data_impact="N/A until release data is inspected."),
            evidence(trigger="NA until the deployment is started."),
            evidence(trigger="N-A until rollback planning completes after deployment failure."),
            evidence(trigger="N–A until rollback planning completes after deployment failure."),
            evidence(owner="To be determined by the team"),
        ]
        for value in cases:
            with self.subTest(value=value):
                self.assertEqual(gate.evaluate(event(body(value)))["status"], "fail")

    def test_recovery_objective_must_be_measurable(self) -> None:
        for objective in ("Restore service as soon as possible.", "Restore version 2 after rollback."):
            with self.subTest(objective=objective):
                value = evidence(recovery_objective=objective)
                self.assertEqual(gate.evaluate(event(body(value)))["status"], "fail")

    def test_non_actionable_long_enough_text_fails_policy(self) -> None:
        vague = evidence(
            trigger="Something bad happened",
            procedure=["Do the rollback now"],
            validation=["Check that it works"],
            data_impact="No data impact at all",
            recovery_objective="Restore version 2",
        )
        self.assertEqual(gate.evaluate(event(body(vague)))["status"], "fail")

        generic_targets = evidence(
            procedure=["Run the recovery procedure immediately."],
            validation=["Check that everything works correctly."],
        )
        self.assertEqual(gate.evaluate(event(body(generic_targets)))["status"], "fail")

    def test_evidence_hidden_in_html_comment_fails_policy(self) -> None:
        self.assertEqual(gate.evaluate(event("<!--\n" + body() + "\n-->"))["status"], "fail")

    def test_each_semantic_field_requires_contract_vocabulary(self) -> None:
        cases = [
            evidence(trigger="The user reports a strange experience today."),
            evidence(procedure=["Ask somebody what should happen next."]),
            evidence(validation=["Look around and decide whether it seems fine."]),
            evidence(data_impact="There is no general data impact after this change."),
            evidence(trigger="The deployment status is healthy."),
        ]
        for value in cases:
            with self.subTest(value=value):
                self.assertEqual(gate.evaluate(event(body(value)))["status"], "fail")

    def test_malformed_event_is_controlled(self) -> None:
        for value in (
            {},
            {"pull_request": []},
            event(body(), number=True),
            event(body(), draft="false"),
            event(body(), head={"sha": "bad"}),
        ):
            with self.subTest(value=value):
                with self.assertRaises(gate.GateError):
                    gate.evaluate(value)


class CliTests(unittest.TestCase):
    def run_cli(self, payload: object) -> tuple[int, dict[str, object]]:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            event_path, output = root / "event.json", root / "report.json"
            event_path.write_text(json.dumps(payload), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--event", str(event_path), "--output", str(output)],
                check=False,
                capture_output=True,
                text=True,
            )
            return completed.returncode, json.loads(output.read_text())

    def test_cli_pass_and_policy_fail_codes(self) -> None:
        self.assertEqual(self.run_cli(event())[0], 0)
        code, report = self.run_cli(event("missing"))
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "fail")

    def test_cli_malformed_input_returns_three(self) -> None:
        code, report = self.run_cli({})
        self.assertEqual(code, 3)
        self.assertEqual(report["status"], "error")


class RepositoryContractTests(unittest.TestCase):
    def test_workflow_is_trusted_read_only_and_pinned(self) -> None:
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("pull_request_target:", text)
        self.assertIn("ref: ${{ github.event.pull_request.base.sha }}", text)
        self.assertIn("persist-credentials: false", text)
        self.assertNotIn("pull_request.head", text)
        self.assertIn("contents: read", text)
        self.assertNotIn("pull-requests: write", text)
        self.assertNotRegex(text, r"uses: actions/[^@\s]+@v\d")

    def test_workflow_has_stable_triggers_name_and_artifact(self) -> None:
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("types: [opened, edited, synchronize, reopened, ready_for_review]", text)
        self.assertIn("name: rollback-evidence", text)
        self.assertIn("if: always()", text)
        self.assertIn("rollback-evidence.json", text)

    def test_template_guidance_cannot_pass_unchanged(self) -> None:
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(gate.evaluate(event(template))["status"], "fail")

    def test_documentation_covers_activation_limits_and_rollback_order(self) -> None:
        text = DOCUMENTATION.read_text(encoding="utf-8")
        self.assertIn("require the stable `rollback-evidence` status check", text)
        self.assertIn("does not execute rollback", text)
        self.assertIn("Remove `rollback-evidence` from required status checks", text)
        self.assertIn("missing or placeholder evidence fails", text)


if __name__ == "__main__":
    unittest.main()
