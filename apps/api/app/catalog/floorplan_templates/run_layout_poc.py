#!/usr/bin/env python3
"""Run layout quality PoC across box, graph-first, module, and optional ResPlan approaches."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    _api_root = Path(__file__).resolve().parents[4]
    _repo_root = _api_root.parent.parent
    sys.path.insert(0, str(_api_root))
    for relative in ("src", "packages/planner"):
        sys.path.insert(0, str(_repo_root / relative))

from app.catalog.floorplan_templates.layout_catalog_builder import (  # noqa: E402
    collect_candidates_for_profile,
    load_poc_profiles,
    select_top_variants,
)
from app.catalog.floorplan_templates.generate_procedural_templates import (  # noqa: E402
    normalize_counts,
    profile_base_slug,
)

_APPROACHES = ("module", "graph_first", "resplan", "box_legacy")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare layout approaches on PoC profiles.")
    parser.add_argument(
        "--poc-config",
        type=Path,
        default=Path(__file__).resolve().parent / "sources" / "poc_profiles.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "poc_output",
    )
    parser.add_argument("--resplan-source", type=Path, default=None)
    parser.add_argument("--variants-per-profile", type=int, default=5)
    parser.add_argument("--skip-review-planner", action="store_true")
    return parser.parse_args()


def run_poc(
    *,
    poc_config: Path,
    output_dir: Path,
    resplan_source: Path | None,
    variants_per_profile: int,
    skip_review_planner: bool,
) -> dict[str, Any]:
    profiles = load_poc_profiles(poc_config)
    output_dir.mkdir(parents=True, exist_ok=True)
    review_tmp = output_dir / ".review_tmp"
    review_tmp.mkdir(parents=True, exist_ok=True)

    profile_reports: list[dict[str, Any]] = []
    approach_wins: Counter[str] = Counter()
    approach_visual_pass: Counter[str] = Counter()

    for index, profile in enumerate(profiles):
        counts = normalize_counts(profile["environment_counts"])
        candidates = collect_candidates_for_profile(
            counts,
            index,
            review_tmp=review_tmp,
            skip_review_planner=skip_review_planner,
            resplan_source=resplan_source,
            approaches=_APPROACHES,
            max_per_approach=12,
        )
        top = select_top_variants(candidates, count=variants_per_profile, require_visual_pass=False)
        by_approach: dict[str, int] = defaultdict(int)
        for c in top:
            by_approach[c.approach] += 1
        winner = max(by_approach.items(), key=lambda kv: kv[1])[0] if by_approach else None
        if winner:
            approach_wins[winner] += 1
        for c in candidates:
            if c.visual_passed:
                approach_visual_pass[c.approach] += 1

        profile_reports.append(
            {
                "profile_id": profile.get("profile_id"),
                "profile_slug": profile_base_slug(counts),
                "tier": profile.get("tier"),
                "environment_counts": counts,
                "candidates_found": len(candidates),
                "variants_selected": len(top),
                "winner_approach": winner,
                "approach_breakdown": dict(by_approach),
                "top_scores": [
                    {"approach": c.approach, "visual_score": c.visual_score, "visual_passed": c.visual_passed}
                    for c in top
                ],
            }
        )

    overall_winner = approach_wins.most_common(1)[0][0] if approach_wins else "graph_first"
    customer_facing = {"module", "graph_first", "resplan"}
    customer_wins = {k: v for k, v in approach_wins.items() if k in customer_facing}
    recommended = max(customer_wins.items(), key=lambda kv: kv[1])[0] if customer_wins else "graph_first"
    report = {
        "profiles_tested": len(profiles),
        "variants_per_profile": variants_per_profile,
        "recommended_approach": recommended,
        "legacy_box_wins": approach_wins.get("box_legacy", 0),
        "approach_wins_by_profile": dict(approach_wins),
        "approach_visual_pass_counts": dict(approach_visual_pass),
        "profile_reports": profile_reports,
        "decision_rationale": (
            "Prefer module when it covers the profile with highest visual scores; "
            "otherwise graph_first for circulation and shared-wall doors; "
            "use ResPlan when source available and valid; "
            "deprecate box_legacy for customer-facing catalog."
        ),
    }
    (output_dir / "poc_review_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    args = _parse_args()
    resplan = args.resplan_source
    if resplan is None:
        for candidate in (
            Path(__file__).resolve().parents[5] / "ResPlan.zip",
            Path(__file__).resolve().parents[5] / "data" / "ResPlan.zip",
        ):
            if candidate.is_file():
                resplan = candidate
                break
    report = run_poc(
        poc_config=args.poc_config,
        output_dir=args.output_dir,
        resplan_source=resplan,
        variants_per_profile=args.variants_per_profile,
        skip_review_planner=args.skip_review_planner,
    )
    print(json.dumps({"recommended_approach": report["recommended_approach"], "profiles": report["profiles_tested"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
