#!/usr/bin/env python3
"""Require a current-head approval from a reviewer other than the PR author."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


PASS = 0
POLICY_FAIL = 2
OPERATIONAL_ERROR = 3
SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
REPOSITORY_RE = re.compile(r"^[^/\s]+/[^/\s]+$")
SUBSTANTIVE_STATES = {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}
IGNORED_STATES = {"COMMENTED", "PENDING"}


class GateError(ValueError):
    """Controlled invalid-input or API error."""


def _load_json(path: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GateError(f"Unable to read valid {label} JSON: {exc}") from exc


def _required_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise GateError(f"{label} must be a non-empty string")
    return value.strip()


def parse_event(event: Any) -> dict[str, Any]:
    if not isinstance(event, dict):
        raise GateError("event must be a JSON object")
    pull_request = event.get("pull_request")
    if not isinstance(pull_request, dict):
        raise GateError("event.pull_request must be an object")

    number = pull_request.get("number", event.get("number"))
    if not isinstance(number, int) or number <= 0:
        raise GateError("pull request number must be a positive integer")

    head = pull_request.get("head")
    author = pull_request.get("user")
    if not isinstance(head, dict) or not isinstance(author, dict):
        raise GateError("pull request head and user must be objects")

    head_sha = _required_string(head.get("sha"), "pull_request.head.sha")
    if not SHA_RE.fullmatch(head_sha):
        raise GateError("pull_request.head.sha must be a 40-character hexadecimal SHA")
    author_login = _required_string(author.get("login"), "pull_request.user.login")

    return {
        "number": number,
        "head_sha": head_sha.lower(),
        "author_login": author_login,
    }


def parse_reviews(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        payload = payload.get("reviews")
    if not isinstance(payload, list):
        raise GateError("reviews must be a JSON array or an object containing a reviews array")

    parsed: list[dict[str, Any]] = []
    for index, review in enumerate(payload):
        if not isinstance(review, dict):
            raise GateError(f"reviews[{index}] must be an object")
        user = review.get("user")
        if not isinstance(user, dict):
            raise GateError(f"reviews[{index}].user must be an object")
        login = _required_string(user.get("login"), f"reviews[{index}].user.login")
        state = _required_string(review.get("state"), f"reviews[{index}].state").upper()
        if state not in SUBSTANTIVE_STATES | IGNORED_STATES:
            raise GateError(f"reviews[{index}].state has unsupported value {state!r}")
        commit_id = review.get("commit_id")
        if commit_id is not None:
            commit_id = _required_string(commit_id, f"reviews[{index}].commit_id").lower()
            if not SHA_RE.fullmatch(commit_id):
                raise GateError(
                    f"reviews[{index}].commit_id must be null or a 40-character hexadecimal SHA"
                )
        parsed.append(
            {
                "login": login,
                "login_key": login.casefold(),
                "user_type": user.get("type") if isinstance(user.get("type"), str) else None,
                "state": state,
                "commit_id": commit_id,
                "submitted_at": review.get("submitted_at"),
                "id": review.get("id"),
            }
        )
    return parsed


def evaluate(event: Any, reviews_payload: Any) -> dict[str, Any]:
    pr = parse_event(event)
    reviews = parse_reviews(reviews_payload)
    author_key = pr["author_login"].casefold()

    latest: dict[str, dict[str, Any]] = {}
    ignored_comment_count = 0
    for review in reviews:
        if review["state"] in IGNORED_STATES:
            ignored_comment_count += 1
            continue
        latest[review["login_key"]] = review

    eligible: list[dict[str, Any]] = []
    author_reviews: list[dict[str, Any]] = []
    stale_approvals: list[dict[str, Any]] = []
    non_approvals: list[dict[str, Any]] = []
    blocking_changes_requested: list[dict[str, Any]] = []

    for review in latest.values():
        public_review = {
            "login": review["login"],
            "user_type": review["user_type"],
            "state": review["state"],
            "commit_id": review["commit_id"],
        }
        if review["login_key"] == author_key:
            author_reviews.append(public_review)
        elif review["state"] == "APPROVED" and review["commit_id"] == pr["head_sha"]:
            eligible.append(public_review)
        elif review["state"] == "APPROVED":
            stale_approvals.append(public_review)
        else:
            non_approvals.append(public_review)
            if review["state"] == "CHANGES_REQUESTED":
                blocking_changes_requested.append(public_review)

    reasons: list[str] = []
    if not eligible:
        reasons.append(
            "No current-head APPROVED review exists from a GitHub login different from the pull request author."
        )
    if author_reviews:
        reasons.append("Author reviews do not satisfy the independent-review requirement.")
    if stale_approvals:
        reasons.append("At least one approval targets a commit other than the current pull request head.")
    if blocking_changes_requested:
        reasons.append("At least one reviewer's latest substantive state is CHANGES_REQUESTED.")

    passed = bool(eligible) and not blocking_changes_requested
    return {
        "schema_version": 1,
        "status": "pass" if passed else "fail",
        "policy": {
            "require_current_head": True,
            "require_distinct_reviewer_login": True,
            "latest_substantive_review_per_login": True,
        },
        "pull_request": {
            "number": pr["number"],
            "head_sha": pr["head_sha"],
            "author_login": pr["author_login"],
        },
        "counts": {
            "reviews_received": len(reviews),
            "latest_substantive_reviewers": len(latest),
            "eligible_current_head_approvals": len(eligible),
            "ignored_comment_or_pending_reviews": ignored_comment_count,
        },
        "eligible_approvals": sorted(eligible, key=lambda item: item["login"].casefold()),
        "author_reviews": sorted(author_reviews, key=lambda item: item["login"].casefold()),
        "stale_approvals": sorted(stale_approvals, key=lambda item: item["login"].casefold()),
        "non_approvals": sorted(non_approvals, key=lambda item: item["login"].casefold()),
        "blocking_changes_requested": sorted(
            blocking_changes_requested, key=lambda item: item["login"].casefold()
        ),
        "reasons": reasons,
    }


def _next_link(header_value: str | None) -> str | None:
    if not header_value:
        return None
    for part in header_value.split(","):
        section = part.strip().split(";")
        if len(section) < 2:
            continue
        url = section[0].strip()
        relations = ";".join(section[1:])
        if 'rel="next"' in relations and url.startswith("<") and url.endswith(">"):
            return url[1:-1]
    return None


def fetch_reviews(api_url: str, repository: str, number: int, token: str) -> list[Any]:
    api_url = _required_string(api_url, "api URL").rstrip("/")
    repository = _required_string(repository, "repository")
    if not REPOSITORY_RE.fullmatch(repository):
        raise GateError("repository must use owner/name format")
    token = _required_string(token, "GitHub token")

    url: str | None = f"{api_url}/repos/{repository}/pulls/{number}/reviews?per_page=100"
    reviews: list[Any] = []
    pages = 0
    while url:
        pages += 1
        if pages > 10:
            raise GateError("review pagination exceeded the 10-page safety limit")
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "floorplan2-independent-review-gate",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(payload, list):
                    raise GateError("GitHub reviews API returned a non-array payload")
                reviews.extend(payload)
                url = _next_link(response.headers.get("Link"))
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            raise GateError(f"GitHub reviews API request failed: {type(exc).__name__}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GateError("GitHub reviews API returned invalid JSON") from exc
    return reviews


def write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as handle:
        handle.write(payload)
        temporary = Path(handle.name)
    temporary.replace(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True, type=Path)
    parser.add_argument("--reviews", type=Path, help="Offline reviews JSON fixture")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--api-url", default=os.environ.get("GITHUB_API_URL", "https://api.github.com"))
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY"))
    parser.add_argument("--token-env", default="GITHUB_TOKEN")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        event = _load_json(args.event, "event")
        pr = parse_event(event)
        if args.reviews:
            reviews = _load_json(args.reviews, "reviews")
        else:
            repository = args.repository
            if not repository:
                raise GateError("repository is required when --reviews is not provided")
            token = os.environ.get(args.token_env)
            if not token:
                raise GateError(f"environment variable {args.token_env} is required")
            reviews = fetch_reviews(args.api_url, repository, pr["number"], token)
        report = evaluate(event, reviews)
        write_report(args.output, report)
        print(
            f"independent-review gate: {report['status']} "
            f"({report['counts']['eligible_current_head_approvals']} eligible approval(s))"
        )
        return PASS if report["status"] == "pass" else POLICY_FAIL
    except GateError as exc:
        report = {
            "schema_version": 1,
            "status": "error",
            "error": str(exc),
        }
        write_report(args.output, report)
        print(f"independent-review gate: error: {exc}", file=sys.stderr)
        return OPERATIONAL_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
