#!/usr/bin/env python3
"""Developer smoke script for the planner package (no Streamlit)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
PLANNER_PKG = ROOT / "packages" / "planner"
VENDOR = ROOT / "vendor" / "acala_engine" / "src"
for path in (str(SRC), str(PLANNER_PKG), str(VENDOR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from planner.contracts import ReviewValidationRequest  # noqa: E402
from planner.review import ReviewPlanner  # noqa: E402
from planner.workspaces import WorkspacePlanner  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run planner wrappers without Streamlit")
    parser.add_argument(
        "--review-bundle",
        type=Path,
        help="Existing review_bundle.json path (fixture mode)",
    )
    args = parser.parse_args()

    workspace_planner = WorkspacePlanner()
    workspace = workspace_planner.get_or_create()
    print(f"workspace={workspace.root}")

    if args.review_bundle and args.review_bundle.is_file():
        review = ReviewPlanner()
        validation = review.validate(
            ReviewValidationRequest(
                review_bundle_path=str(args.review_bundle),
                struct_patch=[],
                main_entry=None,
                electric_board=None,
                require_markers=False,
            )
        )
        print(f"blocking_errors={len(validation.blocking_errors)} warnings={len(validation.warnings)}")
        return 0

    print("No --review-bundle provided; workspace created only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
