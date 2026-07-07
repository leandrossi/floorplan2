#!/usr/bin/env python3
"""Generate tiered realistic floorplan catalog (tier-1 quality + long-tail gaps)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    _api_root = Path(__file__).resolve().parents[4]
    _repo_root = _api_root.parent.parent
    sys.path.insert(0, str(_api_root))
    for relative in ("src", "packages/planner"):
        sys.path.insert(0, str(_repo_root / relative))

from app.catalog.floorplan_templates.generate_procedural_templates import (  # noqa: E402
    enumerate_supported_profiles,
    profile_base_slug,
    profile_label,
)
from app.catalog.floorplan_templates.layout_catalog_builder import (  # noqa: E402
    GENERATOR_VERSION_TIERED,
    collect_candidates_for_profile,
    is_tier1_profile,
    select_top_variants,
    tier1_profiles,
    write_template_artifacts,
)

_VARIANTS_PER_PROFILE = 5


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate tiered realistic floorplan catalog.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
    )
    parser.add_argument("--generator-version", default=GENERATOR_VERSION_TIERED)
    parser.add_argument("--variants-per-profile", type=int, default=_VARIANTS_PER_PROFILE)
    parser.add_argument("--resplan-source", type=Path, default=None)
    parser.add_argument("--tier1-only", action="store_true", help="Only emit tier-1 profiles into catalog.")
    parser.add_argument("--skip-review-planner", action="store_true")
    parser.add_argument("--require-visual-pass-tier1", action="store_true", default=True)
    return parser.parse_args()


def generate_tiered_catalog(
    output_dir: Path,
    *,
    generator_version: str = GENERATOR_VERSION_TIERED,
    variants_per_profile: int = _VARIANTS_PER_PROFILE,
    resplan_source: Path | None = None,
    tier1_only: bool = False,
    skip_review_planner: bool = False,
    require_visual_pass_tier1: bool = True,
) -> dict[str, Any]:
    started = time.perf_counter()
    all_profiles = enumerate_supported_profiles()
    tier1_set = {json.dumps(p, sort_keys=True) for p in tier1_profiles()}
    profiles_to_build = tier1_profiles() if tier1_only else all_profiles

    review_tmp = output_dir / ".generation_tmp"
    review_tmp.mkdir(parents=True, exist_ok=True)

    catalog_entries: list[dict[str, Any]] = []
    profiles_with_shortfall: list[dict[str, Any]] = []
    approach_counter: Counter[str] = Counter()
    templates_valid = 0

    for index, counts in enumerate(profiles_to_build):
        tier = "tier1" if json.dumps(counts, sort_keys=True) in tier1_set else "long_tail"
        candidates = collect_candidates_for_profile(
            counts,
            index,
            review_tmp=review_tmp,
            skip_review_planner=skip_review_planner,
            resplan_source=resplan_source,
            approaches=("resplan", "module", "graph_first"),
            max_per_approach=16,
        )
        require_visual = require_visual_pass_tier1 and tier == "tier1"
        selected = select_top_variants(
            candidates,
            count=variants_per_profile,
            require_visual_pass=require_visual,
        )
        if len(selected) < variants_per_profile and tier == "long_tail" and not require_visual:
            selected = select_top_variants(candidates, count=variants_per_profile, require_visual_pass=False)

        if len(selected) < variants_per_profile:
            profiles_with_shortfall.append(
                {
                    "profile_slug": profile_base_slug(counts),
                    "environment_counts": counts,
                    "tier": tier,
                    "valid_variants": len(selected),
                    "required_variants": variants_per_profile,
                }
            )
            if tier == "tier1":
                continue

        if not selected:
            continue

        entries = write_template_artifacts(
            output_dir,
            counts,
            selected,
            generator_version=generator_version,
        )
        for entry in entries:
            approach_counter[entry.get("layout_approach", "unknown")] += 1
        catalog_entries.extend(entries)
        templates_valid += len(entries)

    catalog = {
        "generator_version": generator_version,
        "source_name": "procedural",
        "catalog_strategy": "tiered_realistic",
        "profiles_expected": len(all_profiles),
        "profiles_built": len({json.dumps(e["environment_counts"], sort_keys=True) for e in catalog_entries}),
        "variants_per_profile": variants_per_profile,
        "tier1_only": tier1_only,
        "templates": sorted(catalog_entries, key=lambda e: e["template_id"]),
    }
    active_ids = {entry["template_id"] for entry in catalog_entries}
    templates_dir = output_dir / "templates"
    previews_dir = output_dir / "previews"
    for stale in templates_dir.glob("proc-*.json"):
        if stale.stem not in active_ids:
            stale.unlink(missing_ok=True)
            preview = previews_dir / f"{stale.stem}.png"
            preview.unlink(missing_ok=True)

    (output_dir / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")

    gap_report: list[dict[str, Any]] = []
    if not tier1_only:
        built_keys = {json.dumps(e["environment_counts"], sort_keys=True) for e in catalog_entries}
        for counts in all_profiles:
            key = json.dumps(counts, sort_keys=True)
            if key in built_keys:
                continue
            gap_report.append(
                {
                    "profile_slug": profile_base_slug(counts),
                    "label": profile_label(counts),
                    "environment_counts": counts,
                    "tier": "tier1" if key in tier1_set else "long_tail",
                    "status": "no_credible_examples",
                }
            )

    duration = time.perf_counter() - started
    report = {
        "generator_version": generator_version,
        "catalog_strategy": "tiered_realistic",
        "profiles_expected": len(all_profiles),
        "tier1_profiles": len(tier1_profiles()),
        "templates_valid": templates_valid,
        "templates_expected_full_coverage": len(all_profiles) * variants_per_profile,
        "profiles_with_shortfall": profiles_with_shortfall,
        "long_tail_gaps": gap_report,
        "layout_approach_counts": dict(approach_counter),
        "duration_seconds": round(duration, 3),
    }
    (output_dir / "generation_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (output_dir / "sources").mkdir(parents=True, exist_ok=True)
    (output_dir / "sources" / "tiered_catalog_manifest.json").write_text(
        json.dumps(
            {
                "generator_version": generator_version,
                "tier1_profile_count": len(tier1_profiles()),
                "templates": templates_valid,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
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

    report = generate_tiered_catalog(
        args.output_dir,
        generator_version=args.generator_version,
        variants_per_profile=args.variants_per_profile,
        resplan_source=resplan,
        tier1_only=args.tier1_only,
        skip_review_planner=args.skip_review_planner,
        require_visual_pass_tier1=args.require_visual_pass_tier1,
    )
    print(
        f"Tiered catalog: {report['templates_valid']} templates, "
        f"{len(report['profiles_with_shortfall'])} shortfalls, "
        f"{len(report['long_tail_gaps'])} long-tail gaps"
    )
    return 0 if not report["profiles_with_shortfall"] or args.tier1_only else 0


if __name__ == "__main__":
    raise SystemExit(main())
