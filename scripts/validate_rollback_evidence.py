#!/usr/bin/env python3
"""Require concrete rollback or recovery evidence in a pull request body."""

from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path
from typing import Any

PASS = 0
POLICY_FAIL = 2
OPERATIONAL_ERROR = 3
SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
BLOCK_RE = re.compile(r"```rollback-evidence[ \t]*\r?\n(.*?)\r?\n```", re.DOTALL)
MAX_BODY_BYTES = 100_000
MAX_BLOCK_BYTES = 20_000
REQUIRED_KEYS = {
    "schema_version",
    "strategy",
    "trigger",
    "procedure",
    "validation",
    "owner",
    "data_impact",
    "recovery_objective",
}
PLACEHOLDERS = {
    "todo",
    "tbd",
    "n/a",
    "na",
    "none yet",
    "unknown",
    "placeholder",
    "fill me",
    "not sure",
}
PLACEHOLDER_PREFIXES = ("describe ", "explain ", "name the ", "state the ", "replace ")
PLACEHOLDER_RE = re.compile(
    r"(?:\b(?:todo|tbd|placeholder|fill me|not sure|none yet|unknown|to be determined|to be decided|not applicable)\b|\bn\s*[/\-–—]?\s*a\b)",
    re.IGNORECASE,
)
TRIGGER_TERMS = re.compile(
    r"\b(?:alert|error|fail(?:s|ed|ure)?|health|latency|metric|monitor|probe|rate|status|threshold|timeout|unavailable|http|database|deploy(?:ment)?)\b",
    re.IGNORECASE,
)
ADVERSE_TERMS = re.compile(
    r"\b(?:alert|above|below|breach(?:ed)?|degrad(?:e|ed|ation)|error|exceed(?:s|ed)?|fail(?:s|ed|ure)?|regression|timeout|unavailable|unhealthy|5\d\d)\b",
    re.IGNORECASE,
)
ACTION_TERMS = re.compile(
    r"\b(?:apply|disable|drain|enable|execute|redeploy|restart|restore|revert|rollback|rotate|run|scale|switch|stop|start|remove|replace)\b",
    re.IGNORECASE,
)
ACTION_TARGET_TERMS = re.compile(
    r"\b(?:branch|commit|config(?:uration)?|container|database|deploy(?:ment)?|endpoint|feature flag|image|migration|queue|release|replica|route|script|service|traffic|version|workflow)\b|`[^`]+`|--[a-z0-9-]+|/[a-z0-9._/-]+",
    re.IGNORECASE,
)
VALIDATION_TERMS = re.compile(
    r"\b(?:assert|check|confirm|health|http|metric|monitor|query|smoke|status|test|validate|verify|zero)\b",
    re.IGNORECASE,
)
VALIDATION_TARGET_TERMS = re.compile(
    r"\b(?:database|endpoint|errors?|health|http|latency|logs?|metric|query|requests?|smoke|status|test|traffic)\b",
    re.IGNORECASE,
)
DATA_TERMS = re.compile(
    r"\b(?:backup|cache|database|file|migration|queue|record|request|restore|replay|retry|schema|transaction)\b",
    re.IGNORECASE,
)
DATA_HANDLING_TERMS = re.compile(
    r"\b(?:compatible|no|none|preserv|replay|restore|retry|unchanged|without)\w*\b",
    re.IGNORECASE,
)
OBJECTIVE_RE = re.compile(
    r"\b(?:rto\s*)?\d+(?:\.\d+)?\s*(?:seconds?|minutes?|hours?|days?|%)\b",
    re.IGNORECASE,
)
OBJECTIVE_TARGET_TERMS = re.compile(
    r"\b(?:availability|health|recovery|requests?|restore|service|traffic)\b",
    re.IGNORECASE,
)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


class GateError(ValueError):
    """Controlled malformed-input error."""


def _load_json(path: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GateError(f"Unable to read valid {label} JSON: {exc}") from exc


def _text(value: Any, label: str, minimum: int = 8) -> str:
    if not isinstance(value, str):
        raise GateError(f"{label} must be a string")
    cleaned = value.strip()
    if len(cleaned) < minimum:
        raise GateError(f"{label} must contain at least {minimum} characters")
    if cleaned.casefold() in PLACEHOLDERS:
        raise GateError(f"{label} cannot be a placeholder")
    if cleaned.casefold().startswith(PLACEHOLDER_PREFIXES):
        raise GateError(f"{label} cannot retain template guidance")
    if PLACEHOLDER_RE.search(cleaned) or "[...]" in cleaned or "<...>" in cleaned:
        raise GateError(f"{label} cannot contain placeholder language")
    return cleaned


def parse_event(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise GateError("event must be a JSON object")
    pr = payload.get("pull_request")
    if not isinstance(pr, dict):
        raise GateError("event.pull_request must be an object")
    number = pr.get("number", payload.get("number"))
    if type(number) is not int or number <= 0:
        raise GateError("pull request number must be a positive integer")
    user, head = pr.get("user"), pr.get("head")
    if not isinstance(user, dict) or not isinstance(head, dict):
        raise GateError("pull request user and head must be objects")
    author = _text(user.get("login"), "pull_request.user.login", 1)
    head_sha = _text(head.get("sha"), "pull_request.head.sha", 40).lower()
    if not SHA_RE.fullmatch(head_sha):
        raise GateError("pull_request.head.sha must be a 40-character hexadecimal SHA")
    draft = pr.get("draft")
    if type(draft) is not bool:
        raise GateError("pull_request.draft must be boolean")
    body = pr.get("body")
    if body is None:
        body = ""
    if not isinstance(body, str):
        raise GateError("pull_request.body must be a string or null")
    if len(body.encode("utf-8")) > MAX_BODY_BYTES:
        raise GateError("pull request body exceeds the 100000-byte safety limit")
    return {"number": number, "author_login": author, "head_sha": head_sha, "draft": draft, "body": body}


def _list_of_actions(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise GateError(f"{label} must be a non-empty JSON array")
    if len(value) > 20:
        raise GateError(f"{label} cannot contain more than 20 items")
    return [_text(item, f"{label}[{index}]", 12) for index, item in enumerate(value)]


def _require_pattern(value: str, pattern: re.Pattern[str], message: str) -> str:
    if not pattern.search(value):
        raise GateError(message)
    return value


def parse_evidence(body: str) -> dict[str, Any]:
    visible_body = HTML_COMMENT_RE.sub("", body)
    blocks = BLOCK_RE.findall(visible_body)
    if len(blocks) != 1:
        raise GateError("pull request body must contain exactly one fenced rollback-evidence block")
    raw = blocks[0]
    if len(raw.encode("utf-8")) > MAX_BLOCK_BYTES:
        raise GateError("rollback-evidence block exceeds the 20000-byte safety limit")
    try:
        evidence = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise GateError(f"rollback-evidence block must contain valid JSON: {exc}") from exc
    if not isinstance(evidence, dict):
        raise GateError("rollback-evidence JSON must be an object")
    keys = set(evidence)
    if keys != REQUIRED_KEYS:
        raise GateError(f"rollback-evidence keys must be exactly {sorted(REQUIRED_KEYS)}")
    if evidence["schema_version"] != 1 or type(evidence["schema_version"]) is not int:
        raise GateError("schema_version must be integer 1")
    strategy = evidence["strategy"]
    if strategy not in {"rollback", "recovery"}:
        raise GateError("strategy must be rollback or recovery")
    trigger = _require_pattern(
        _text(evidence["trigger"], "trigger", 16),
        TRIGGER_TERMS,
        "trigger must name an observable failure, alert, metric, status, or deployment condition",
    )
    _require_pattern(
        trigger,
        ADVERSE_TERMS,
        "trigger must state an adverse signal, breached threshold, failure, or regression",
    )
    procedure = _list_of_actions(evidence["procedure"], "procedure")
    for index, action in enumerate(procedure):
        _require_pattern(action, ACTION_TERMS, f"procedure[{index}] must name a concrete recovery action")
        _require_pattern(action, ACTION_TARGET_TERMS, f"procedure[{index}] must identify the action target")
    validation = _list_of_actions(evidence["validation"], "validation")
    for index, check in enumerate(validation):
        _require_pattern(check, VALIDATION_TERMS, f"validation[{index}] must name a concrete verification")
        _require_pattern(check, VALIDATION_TARGET_TERMS, f"validation[{index}] must identify the verification target")
    data_impact = _text(evidence["data_impact"], "data_impact", 20)
    _require_pattern(
        data_impact,
        DATA_TERMS,
        "data_impact must identify affected data, schema, queues, requests, files, or backups",
    )
    _require_pattern(
        data_impact,
        DATA_HANDLING_TERMS,
        "data_impact must explain preservation, compatibility, restore, replay, or retry handling",
    )
    recovery_objective = _text(evidence["recovery_objective"], "recovery_objective", 12)
    if not OBJECTIVE_RE.search(recovery_objective):
        raise GateError("recovery_objective must contain a numeric duration, RTO, or percentage target")
    _require_pattern(
        recovery_objective,
        OBJECTIVE_TARGET_TERMS,
        "recovery_objective must identify the service, traffic, requests, health, or recovery target",
    )
    return {
        "schema_version": 1,
        "strategy": strategy,
        "trigger": trigger,
        "procedure": procedure,
        "validation": validation,
        "owner": _text(evidence["owner"], "owner", 3),
        "data_impact": data_impact,
        "recovery_objective": recovery_objective,
    }


def evaluate(event_payload: Any) -> dict[str, Any]:
    pr = parse_event(event_payload)
    report: dict[str, Any] = {
        "schema_version": 1,
        "status": "fail",
        "pull_request": {key: pr[key] for key in ("number", "author_login", "head_sha", "draft")},
        "policy": {"required_block": "rollback-evidence", "applies_to": "every non-draft pull request"},
        "evidence": None,
        "reasons": [],
    }
    if pr["draft"]:
        report["status"] = "pass"
        report["policy"]["draft_exemption"] = True
        return report
    try:
        report["evidence"] = parse_evidence(pr["body"])
    except GateError as exc:
        report["reasons"] = [str(exc)]
        return report
    report["status"] = "pass"
    return report


def write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(payload)
        temporary = Path(handle.name)
    temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = evaluate(_load_json(args.event, "event"))
        write_report(args.output, report)
        return PASS if report["status"] == "pass" else POLICY_FAIL
    except GateError as exc:
        write_report(args.output, {"schema_version": 1, "status": "error", "error": str(exc)})
        return OPERATIONAL_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
