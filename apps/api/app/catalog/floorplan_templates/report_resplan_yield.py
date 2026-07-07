"""Report ResPlan rasterization yield per manifest profile (offline spike)."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .import_resplan_templates import _build_candidates, _select_profile_candidates
from .resplan_minimal_utils import build_template_matrices, load_resplan_plans, validate_template_matrices
from .template_validation import review_blocking_errors


def _error_codes(blocking_errors: list[str]) -> list[str]:
    codes: list[str] = []
    for error in blocking_errors:
        if error.startswith("["):
            end = error.find("]")
            if end > 1:
                codes.append(error[1:end])
                continue
        codes.append(error)
    return codes


def analyze_resplan_yield(
    *,
    source_path: Path,
    manifest_path: Path,
    render_fallback: bool = True,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    profiles = manifest.get("profiles") or []
    plans = load_resplan_plans(source_path)
    candidates = _build_candidates(plans, source_path)

    profile_reports: list[dict[str, Any]] = []
    for profile in profiles:
        profile_id = str(profile["profile_id"])
        target_counts = {key: max(0, int(profile["environment_counts"].get(key, 0) or 0)) for key in profile["environment_counts"]}
        matches = _select_profile_candidates(
            candidates,
            profile_id=profile_id,
            target_counts=target_counts,
            target_count=int(profile.get("target_count") or 10),
            selected_plan_ids=None,
            require_preview=not render_fallback,
        )
        error_counter: Counter[str] = Counter()
        valid_plan_ids: list[str] = []
        for candidate in matches:
            try:
                struct, rooms, rooms_inferred = build_template_matrices(candidate.plan)
                validate_template_matrices(struct, rooms, rooms_inferred)
            except Exception:
                error_counter["MATRIX_BUILD_FAILED"] += 1
                continue
            blocking = review_blocking_errors(struct)
            if blocking:
                for code in _error_codes(blocking):
                    error_counter[code] += 1
                continue
            valid_plan_ids.append(candidate.plan_id)

        profile_reports.append(
            {
                "profile_id": profile_id,
                "environment_counts": target_counts,
                "exact_matches": len(matches),
                "valid_after_raster": len(valid_plan_ids),
                "top_errors": dict(error_counter.most_common(8)),
                "sample_valid_plan_ids": valid_plan_ids[:10],
            }
        )

    return {
        "source_path": str(source_path),
        "plans_loaded": len(plans),
        "candidates_parsed": len(candidates),
        "profiles": profile_reports,
    }


def print_report(report: dict[str, Any]) -> None:
    print(f"source={report['source_path']}")
    print(f"plans_loaded={report['plans_loaded']} candidates_parsed={report['candidates_parsed']}")
    print("profile_id | exact_matches | valid_after_raster | top_errors")
    for profile in report["profiles"]:
        errors = ", ".join(f"{code}:{count}" for code, count in profile["top_errors"].items()) or "-"
        print(
            f"{profile['profile_id']:16} | "
            f"{profile['exact_matches']:13} | "
            f"{profile['valid_after_raster']:18} | "
            f"{errors}"
        )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Report ResPlan validation yield per manifest profile.")
    parser.add_argument("--plans", type=Path, required=True, help="Path to ResPlan.zip, PKL, or JSON fixture.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--json-out", type=Path, help="Optional path to write JSON report.")
    parser.add_argument("--render-fallback", action="store_true", help="Count plans without dataset PNG previews.")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    report = analyze_resplan_yield(
        source_path=args.plans,
        manifest_path=args.manifest,
        render_fallback=args.render_fallback,
    )
    print_report(report)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        print(f"Wrote {args.json_out}")


if __name__ == "__main__":
    main()
