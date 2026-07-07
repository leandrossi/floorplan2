#!/usr/bin/env python3
"""Offline CLI to generate the full procedural floorplan catalog (720 x 5 templates)."""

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
    GENERATOR_VERSION_DEFAULT,
    VARIANTS_PER_PROFILE_DEFAULT,
    enumerate_supported_profiles,
    generate_layout,
    profile_label,
    profile_seed,
    template_id_for_profile,
    template_payload,
    write_preview,
)
from app.catalog.floorplan_templates.template_validation import (  # noqa: E402
    materialized_review_blocking_errors,
    matrix_checksum,
    normalize_error_code,
    review_blocking_errors,
    validate_procedural_payload,
)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate procedural floorplan catalog artifacts.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Catalog root directory (catalog.json, templates/, previews/).",
    )
    parser.add_argument(
        "--generator-version",
        default=GENERATOR_VERSION_DEFAULT,
        help="Generator version stored in template metadata.",
    )
    parser.add_argument(
        "--variants-per-profile",
        type=int,
        default=VARIANTS_PER_PROFILE_DEFAULT,
        help="Valid distinct variants required per environment profile.",
    )
    parser.add_argument(
        "--skip-review-planner",
        action="store_true",
        help="Skip ReviewPlanner.validate() during generation (dev only).",
    )
    return parser.parse_args()


def _write_generation_report(
    output_dir: Path,
    *,
    generator_version: str,
    variants_per_profile: int,
    profiles_expected: int,
    templates_valid: int,
    profiles_with_shortfall: list[dict[str, Any]],
    rejected_by_error: Counter[str],
    duration_seconds: float,
    window_exceptions: Counter[str],
) -> None:
    report = {
        "generator_version": generator_version,
        "profiles_expected": profiles_expected,
        "variants_per_profile": variants_per_profile,
        "templates_expected": profiles_expected * variants_per_profile,
        "templates_valid": templates_valid,
        "profiles_with_shortfall": profiles_with_shortfall,
        "rejected_candidates": int(sum(rejected_by_error.values())),
        "errors_by_code": dict(sorted(rejected_by_error.items())),
        "window_exceptions_by_room_type": dict(sorted(window_exceptions.items())),
        "duration_seconds": round(duration_seconds, 3),
    }
    (output_dir / "generation_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _collect_profile_variants(
    counts: dict[str, int],
    profile_index: int,
    *,
    variants_per_profile: int,
    generator_version: str,
    review_tmp: Path,
    skip_review_planner: bool,
    rejected_by_error: Counter[str],
    window_exceptions: Counter[str],
) -> list[dict[str, Any]]:
    accepted: list[dict[str, Any]] = []
    seen_checksums: set[str] = set()
    seed = profile_seed(profile_index, 1)
    attempts = 0
    max_attempts = max(variants_per_profile * 96, 384)

    while len(accepted) < variants_per_profile and attempts < max_attempts:
        attempts += 1
        try:
            struct, rooms, inferred, _specs, window_exc = generate_layout(counts, seed)
        except ValueError:
            seed += 1
            continue
        seed += 1

        checksum = matrix_checksum(struct, rooms, inferred)
        if checksum in seen_checksums:
            continue

        blocking = review_blocking_errors(struct)
        if blocking:
            for message in blocking:
                rejected_by_error[normalize_error_code(message)] += 1
            continue

        variant_index = len(accepted) + 1
        template_id = template_id_for_profile(counts, variant_index)
        payload = template_payload(
            template_id=template_id,
            label=profile_label(counts),
            environment_counts=counts,
            struct=struct,
            rooms=rooms,
            rooms_inferred=inferred,
            seed=seed - 1,
            variant_index=variant_index,
            generator_version=generator_version,
            window_exceptions=window_exc or None,
        )
        payload_errors = validate_procedural_payload(payload)
        if payload_errors:
            for message in payload_errors:
                rejected_by_error[normalize_error_code(message)] += 1
            continue

        if not skip_review_planner:
            materialized_errors = materialized_review_blocking_errors(
                payload["struct"],
                payload["rooms"],
                payload["rooms_inferred"],
                cell_size_m=float(payload["cell_size_m"]),
                tmp_dir=review_tmp / template_id,
            )
            if materialized_errors:
                for message in materialized_errors:
                    rejected_by_error[normalize_error_code(message)] += 1
                continue

        for exception in window_exc:
            window_exceptions[exception] += 1

        seen_checksums.add(checksum)
        accepted.append(payload)

    return accepted


def generate_catalog(
    output_dir: Path,
    *,
    generator_version: str = GENERATOR_VERSION_DEFAULT,
    variants_per_profile: int = VARIANTS_PER_PROFILE_DEFAULT,
    skip_review_planner: bool = False,
) -> dict[str, Any]:
    started = time.perf_counter()
    profiles = enumerate_supported_profiles()
    templates_dir = output_dir / "templates"
    previews_dir = output_dir / "previews"
    sources_dir = output_dir / "sources"
    templates_dir.mkdir(parents=True, exist_ok=True)
    previews_dir.mkdir(parents=True, exist_ok=True)
    sources_dir.mkdir(parents=True, exist_ok=True)

    catalog_entries: list[dict[str, Any]] = []
    rejected_by_error: Counter[str] = Counter()
    window_exceptions: Counter[str] = Counter()
    profiles_with_shortfall: list[dict[str, Any]] = []
    templates_valid = 0

    review_tmp = output_dir / ".generation_tmp"
    review_tmp.mkdir(parents=True, exist_ok=True)

    for profile_index, counts in enumerate(profiles):
        payloads = _collect_profile_variants(
            counts,
            profile_index,
            variants_per_profile=variants_per_profile,
            generator_version=generator_version,
            review_tmp=review_tmp,
            skip_review_planner=skip_review_planner,
            rejected_by_error=rejected_by_error,
            window_exceptions=window_exceptions,
        )
        if len(payloads) < variants_per_profile:
            profiles_with_shortfall.append(
                {
                    "environment_counts": counts,
                    "valid_variants": len(payloads),
                    "required_variants": variants_per_profile,
                }
            )
            continue

        for payload in payloads:
            template_id = str(payload["template_id"])
            template_path = templates_dir / f"{template_id}.json"
            preview_path = previews_dir / f"{template_id}.png"
            template_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            write_preview(
                payload["struct"],
                payload["rooms"],
                preview_path,
                rooms_metadata=payload["rooms_metadata"],
            )
            catalog_entries.append(
                {
                    "template_id": template_id,
                    "version": payload["version"],
                    "label": payload["label"],
                    "preview_image": payload["preview_image"],
                    "environment_counts": payload["environment_counts"],
                    "variant_index": payload["variant_index"],
                    "generator_version": generator_version,
                    "matrix_checksum": payload["matrix_checksum"],
                }
            )
            templates_valid += 1

    catalog = {
        "generator_version": generator_version,
        "source_name": "procedural",
        "profiles_expected": len(profiles),
        "variants_per_profile": variants_per_profile,
        "templates": sorted(catalog_entries, key=lambda entry: (entry["template_id"], entry["version"])),
    }
    (output_dir / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "generator_version": generator_version,
        "profiles": len(profiles),
        "templates": templates_valid,
        "catalog_path": "catalog.json",
    }
    (sources_dir / "procedural_catalog_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    duration = time.perf_counter() - started
    _write_generation_report(
        output_dir,
        generator_version=generator_version,
        variants_per_profile=variants_per_profile,
        profiles_expected=len(profiles),
        templates_valid=templates_valid,
        profiles_with_shortfall=profiles_with_shortfall,
        rejected_by_error=rejected_by_error,
        duration_seconds=duration,
        window_exceptions=window_exceptions,
    )

    return {
        "templates_valid": templates_valid,
        "profiles_with_shortfall": profiles_with_shortfall,
        "duration_seconds": duration,
    }


def main() -> int:
    args = _parse_args()
    result = generate_catalog(
        args.output_dir,
        generator_version=args.generator_version,
        variants_per_profile=args.variants_per_profile,
        skip_review_planner=args.skip_review_planner,
    )
    expected = len(enumerate_supported_profiles()) * args.variants_per_profile
    if result["templates_valid"] != expected or result["profiles_with_shortfall"]:
        print(
            f"Catalog generation incomplete: {result['templates_valid']}/{expected} templates, "
            f"{len(result['profiles_with_shortfall'])} profile shortfalls.",
            file=sys.stderr,
        )
        return 1
    print(
        f"Generated {result['templates_valid']} templates in {result['duration_seconds']:.1f}s "
        f"into {args.output_dir}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
