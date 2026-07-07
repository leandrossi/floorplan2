"""Offline ResPlan + procedural hybrid catalog importer.

Runtime API code reads the generated static catalog only. This tool is for
development/regeneration from a local ResPlan ZIP/PKL or procedural fill.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

try:
    from .generate_procedural_templates import (
        generate_distinct_layouts,
        normalize_counts,
        template_payload as procedural_template_payload,
        write_preview as write_procedural_preview,
    )
    from .resplan_minimal_utils import (
        CELL_SIZE_M,
        ENVIRONMENT_COUNT_KEYS,
        GRID_SHAPE,
        build_template_matrices,
        environment_counts,
        load_resplan_plans,
        plan_id,
        render_preview_from_matrices,
        useful_area,
        validate_template_matrices,
    )
    from .template_validation import review_blocking_errors
except ImportError:  # pragma: no cover - direct script execution
    from generate_procedural_templates import (
        generate_distinct_layouts,
        normalize_counts,
        template_payload as procedural_template_payload,
        write_preview as write_procedural_preview,
    )
    from resplan_minimal_utils import (
        CELL_SIZE_M,
        ENVIRONMENT_COUNT_KEYS,
        GRID_SHAPE,
        build_template_matrices,
        environment_counts,
        load_resplan_plans,
        plan_id,
        render_preview_from_matrices,
        useful_area,
        validate_template_matrices,
    )
    from template_validation import review_blocking_errors

SOURCE_META = {
    "source_name": "ResPlan",
    "source_url": "https://github.com/m-agour/ResPlan",
    "license_notes": "MIT License. Derived from ResPlan dataset; subset normalized in-repo.",
}

_REPO_ROOT = Path(__file__).resolve().parents[5]


@dataclass(frozen=True)
class Candidate:
    plan: dict[str, Any]
    plan_id: str
    counts: dict[str, int]
    area: float
    preview_path: Path | None


def import_hybrid_catalog(
    *,
    manifest_path: Path,
    output_dir: Path,
    source_path: Path | None = None,
    templates_per_profile: int = 10,
    render_fallback: bool = False,
    delete_unlisted: bool = True,
    reuse_existing_resplan: bool = True,
    procedural_fill: bool = True,
) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    profiles = manifest.get("profiles") or []
    if not profiles:
        raise ValueError("Manifest must define at least one profile")

    candidates: list[Candidate] = []
    if source_path is not None:
        plans = load_resplan_plans(source_path)
        candidates = _build_candidates(plans, source_path)

    templates_dir = output_dir / "templates"
    previews_dir = output_dir / "previews"
    sources_dir = output_dir / "sources"
    templates_dir.mkdir(parents=True, exist_ok=True)
    previews_dir.mkdir(parents=True, exist_ok=True)
    sources_dir.mkdir(parents=True, exist_ok=True)

    catalog_entries: list[dict[str, Any]] = []
    selected_plan_ids: dict[str, list[str]] = {}
    selected_template_files: set[str] = set()
    selected_preview_files: set[str] = set()

    for profile in profiles:
        profile_id = str(profile["profile_id"])
        target_count = int(profile.get("target_count") or templates_per_profile)
        target_counts = _normalize_manifest_counts(profile["environment_counts"])
        label = str(profile.get("label") or _label_for_counts(target_counts))
        selected_plan_ids[profile_id] = []

        resplan_payloads: list[dict[str, Any]] = []
        if reuse_existing_resplan:
            for payload in _load_existing_resplan_templates(templates_dir, profile_id, target_counts):
                if len(resplan_payloads) >= target_count:
                    break
                resplan_payloads.append(payload)

        if candidates:
            profile_candidates = _select_profile_candidates(
                candidates,
                profile_id=profile_id,
                target_counts=target_counts,
                target_count=target_count,
                selected_plan_ids=manifest.get("selected_plan_ids", {}).get(profile_id),
                require_preview=not render_fallback,
            )
            seen_plan_ids = {payload.get("source_plan_id") for payload in resplan_payloads}
            for candidate in profile_candidates:
                if len(resplan_payloads) >= target_count:
                    break
                if candidate.plan_id in seen_plan_ids:
                    continue
                try:
                    struct, rooms, rooms_inferred = build_template_matrices(candidate.plan)
                    validate_template_matrices(struct, rooms, rooms_inferred)
                except Exception:
                    continue
                if review_blocking_errors(struct):
                    continue
                payload = {
                    "template_id": "",
                    "version": 1,
                    "label": label,
                    "environment_counts": target_counts,
                    "cell_size_m": CELL_SIZE_M,
                    "grid_shape": GRID_SHAPE,
                    "struct": struct,
                    "rooms": rooms,
                    "rooms_inferred": rooms_inferred,
                    "preview_image": "",
                    **SOURCE_META,
                    "source_plan_id": candidate.plan_id,
                    "_dataset_preview_source": str(candidate.preview_path) if candidate.preview_path else None,
                }
                resplan_payloads.append(payload)
                seen_plan_ids.add(candidate.plan_id)

        procedural_needed = max(0, target_count - len(resplan_payloads)) if procedural_fill else 0
        procedural_layouts = (
            generate_distinct_layouts(target_counts, count=procedural_needed, start_seed=_procedural_seed(profile_id))
            if procedural_needed
            else []
        )

        profile_payloads: list[dict[str, Any]] = []
        for index, payload in enumerate(resplan_payloads[:target_count], start=1):
            renumbered = dict(payload)
            old_preview_name = str(payload.get("preview_image") or "")
            template_id = f"resplan-{profile_id}-{index:03d}"
            preview_name = f"{template_id}.png"
            renumbered["template_id"] = template_id
            renumbered["preview_image"] = preview_name
            if old_preview_name and old_preview_name != preview_name:
                renumbered["_legacy_preview_path"] = str(previews_dir / old_preview_name)
            profile_payloads.append(renumbered)
            if payload.get("source_plan_id"):
                selected_plan_ids[profile_id].append(str(payload["source_plan_id"]))

        proc_start = len(profile_payloads) + 1
        for offset, layout in enumerate(procedural_layouts):
            struct, rooms, rooms_inferred, seed = layout[:4]
            index = proc_start + offset
            template_id = f"proc-{profile_id}-{index:03d}"
            profile_payloads.append(
                procedural_template_payload(
                    template_id=template_id,
                    label=label,
                    environment_counts=target_counts,
                    struct=struct,
                    rooms=rooms,
                    rooms_inferred=rooms_inferred,
                    seed=seed,
                    variant_index=index,
                )
            )

        for payload in profile_payloads:
            template_id = payload["template_id"]
            preview_name = payload["preview_image"]
            template_path = templates_dir / f"{template_id}.json"
            preview_path = previews_dir / preview_name
            write_payload = {key: value for key, value in payload.items() if not key.startswith("_")}
            template_path.write_text(json.dumps(write_payload, indent=2, sort_keys=True), encoding="utf-8")
            if payload.get("source_name") == "ResPlan":
                legacy_preview = payload.get("_legacy_preview_path")
                dataset_preview = payload.get("_dataset_preview_source")
                if legacy_preview and Path(legacy_preview).is_file():
                    shutil.copy2(legacy_preview, preview_path)
                elif dataset_preview and Path(dataset_preview).is_file():
                    shutil.copy2(dataset_preview, preview_path)
                elif render_fallback or not preview_path.is_file():
                    render_preview_from_matrices(payload["struct"], payload["rooms"], preview_path)
            else:
                write_procedural_preview(
                    np.asarray(payload["struct"], dtype=np.uint8),
                    np.asarray(payload["rooms"], dtype=np.int32),
                    preview_path,
                )
            selected_template_files.add(template_path.name)
            selected_preview_files.add(preview_name)
            catalog_entries.append(
                {
                    "template_id": template_id,
                    "version": 1,
                    "label": payload["label"],
                    "environment_counts": target_counts,
                    "preview_image": preview_name,
                }
            )

    catalog_doc = {"templates": sorted(catalog_entries, key=lambda entry: entry["template_id"])}
    (output_dir / "catalog.json").write_text(json.dumps(catalog_doc, indent=2, sort_keys=True), encoding="utf-8")

    output_manifest = dict(manifest)
    output_manifest["selected_plan_ids"] = selected_plan_ids
    (sources_dir / "resplan_subset_manifest.json").write_text(
        json.dumps(output_manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    if delete_unlisted:
        _delete_unlisted(templates_dir, "*.json", selected_template_files)
        _delete_unlisted(previews_dir, "*.png", selected_preview_files)

    return len(catalog_entries)


def import_resplan_catalog(
    *,
    source_path: Path,
    manifest_path: Path,
    output_dir: Path,
    templates_per_profile: int = 10,
    render_fallback: bool = False,
    delete_unlisted: bool = True,
) -> int:
    return import_hybrid_catalog(
        manifest_path=manifest_path,
        output_dir=output_dir,
        source_path=source_path,
        templates_per_profile=templates_per_profile,
        render_fallback=render_fallback,
        delete_unlisted=delete_unlisted,
        reuse_existing_resplan=False,
        procedural_fill=False,
    )


def _load_existing_resplan_templates(
    templates_dir: Path,
    profile_id: str,
    target_counts: dict[str, int],
) -> list[dict[str, Any]]:
    if not templates_dir.is_dir():
        return []
    payloads: list[dict[str, Any]] = []
    for path in sorted(templates_dir.glob(f"resplan-{profile_id}-*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if normalize_counts(payload.get("environment_counts") or {}) != target_counts:
            continue
        if payload.get("source_name") != "ResPlan":
            continue
        if review_blocking_errors(payload["struct"]):
            continue
        payloads.append(payload)
    payloads.sort(key=lambda item: item["template_id"])
    return payloads


def _procedural_seed(profile_id: str) -> int:
    return sum(ord(char) for char in profile_id) % 997


def _build_candidates(plans: list[dict[str, Any]], source_path: Path) -> list[Candidate]:
    candidates: list[Candidate] = []
    for index, plan in enumerate(plans):
        pid = plan_id(plan, index)
        try:
            counts = environment_counts(plan)
            area = useful_area(plan)
        except Exception:
            continue
        candidates.append(
            Candidate(
                plan=plan,
                plan_id=pid,
                counts=counts,
                area=area,
                preview_path=_find_preview_path(plan, source_path),
            )
        )
    return candidates


def _select_profile_candidates(
    candidates: list[Candidate],
    *,
    profile_id: str,
    target_counts: dict[str, int],
    target_count: int,
    selected_plan_ids: list[str] | None,
    require_preview: bool,
) -> list[Candidate]:
    matches = [candidate for candidate in candidates if candidate.counts == target_counts]
    if require_preview:
        matches = [candidate for candidate in matches if candidate.preview_path is not None]
    if selected_plan_ids:
        selected_order = {str(plan_id_): index for index, plan_id_ in enumerate(selected_plan_ids)}
        matches.sort(
            key=lambda candidate: (
                0 if candidate.plan_id in selected_order else 1,
                selected_order.get(candidate.plan_id, 0),
                candidate.preview_path is None,
                -candidate.area,
                _natural_plan_id(candidate.plan_id),
            )
        )
    else:
        matches.sort(key=lambda candidate: (candidate.preview_path is None, -candidate.area, _natural_plan_id(candidate.plan_id)))
    return matches


def _review_blocking_errors(struct: list[list[int]]) -> list[str]:
    return review_blocking_errors(struct)


def _write_preview(
    *,
    candidate: Candidate,
    preview_path: Path,
    render_fallback: bool,
    struct: list[list[int]],
    rooms: list[list[int]],
) -> str:
    if candidate.preview_path is not None:
        shutil.copy2(candidate.preview_path, preview_path)
        return "dataset_png"
    if not render_fallback:
        raise ValueError(f"Plan {candidate.plan_id} has no dataset PNG preview")
    render_preview_from_matrices(struct, rooms, preview_path)
    return "render_fallback_from_resplan_geometry"


def _find_preview_path(plan: dict[str, Any], source_path: Path) -> Path | None:
    explicit = plan.get("preview_image") or plan.get("preview_path") or plan.get("png_path")
    if explicit:
        explicit_path = Path(str(explicit))
        candidates = [explicit_path]
        if not explicit_path.is_absolute():
            candidates.append(source_path.parent / explicit_path)
        for candidate in candidates:
            if candidate.is_file():
                return candidate
    pid = str(plan.get("id") or plan.get("plan_id") or "")
    if not pid:
        return None
    for dirname in ("previews", "preview", "png", "images"):
        for candidate in (
            source_path.parent / dirname / f"{pid}.png",
            source_path.parent / dirname / f"plan-{pid}.png",
            source_path.parent / dirname / f"{pid.zfill(6)}.png" if pid.isdigit() else source_path.parent / dirname / f"{pid}.png",
        ):
            if candidate.is_file():
                return candidate
    return None


def _normalize_manifest_counts(raw_counts: dict[str, Any]) -> dict[str, int]:
    return {key: max(0, int(raw_counts.get(key, 0) or 0)) for key in ENVIRONMENT_COUNT_KEYS}


def _label_for_counts(counts: dict[str, int]) -> str:
    parts = [
        f"{counts['dormitorios']} dormitorio{'s' if counts['dormitorios'] != 1 else ''}",
        f"{counts['banos']} bano{'s' if counts['banos'] != 1 else ''}",
        "living comedor",
    ]
    if counts["otros"]:
        parts.append(f"{counts['otros']} otros")
    return ", ".join(parts)


def _natural_plan_id(value: str) -> tuple[int, str]:
    return (int(value), value) if value.isdigit() else (10**12, value)


def _delete_unlisted(directory: Path, pattern: str, keep_names: set[str]) -> None:
    for path in directory.glob(pattern):
        if path.name not in keep_names:
            path.unlink()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate static hybrid floorplan template catalog.")
    parser.add_argument("--resplan-zip", dest="source_path", type=Path, help="Path to local ResPlan.zip")
    parser.add_argument("--plans", dest="plans_path", type=Path, help="Path to local PKL or JSON fixture")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--templates-per-profile", type=int, default=10)
    parser.add_argument("--render-fallback", action="store_true", help="Render PNG previews from geometry when dataset PNGs are absent.")
    parser.add_argument("--keep-unlisted", action="store_true", help="Keep templates/previews not listed in the generated catalog.")
    parser.add_argument(
        "--no-reuse-existing-resplan",
        action="store_true",
        help="Do not reuse existing resplan-*.json templates from output-dir before mining.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    source_path = args.source_path or args.plans_path
    written = import_hybrid_catalog(
        manifest_path=args.manifest,
        output_dir=args.output_dir,
        source_path=source_path,
        templates_per_profile=args.templates_per_profile,
        render_fallback=args.render_fallback,
        delete_unlisted=not args.keep_unlisted,
        reuse_existing_resplan=not args.no_reuse_existing_resplan,
    )
    print(f"Templates written: {written}")
    print(f"Catalog: {args.output_dir / 'catalog.json'}")
    print(f"Previews: {args.output_dir / 'previews'}")


if __name__ == "__main__":
    main()
