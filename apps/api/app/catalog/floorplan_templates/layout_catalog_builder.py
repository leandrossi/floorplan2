"""Shared helpers for tiered / PoC catalog generation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

from .generate_procedural_templates import (
    GENERATOR_VERSION_DEFAULT,
    build_rooms_metadata,
    enumerate_supported_profiles,
    generate_distinct_layouts,
    normalize_counts,
    profile_base_slug,
    profile_label,
    profile_seed,
    template_id_for_profile,
    template_payload,
    write_preview,
)
from .layout_graph_first import generate_graph_first_variants
from .layout_modules import generate_module_variants
from .template_validation import (
    materialized_review_blocking_errors,
    matrix_checksum,
    review_blocking_errors,
    validate_procedural_payload,
)
from .visual_quality import VisualAcceptanceChecklist, score_visual_quality

LayoutApproach = Literal["resplan", "module", "graph_first", "box_legacy"]
GENERATOR_VERSION_TIERED = "realistic-v1"


@dataclass
class LayoutCandidate:
    approach: LayoutApproach
    struct: np.ndarray
    rooms: np.ndarray
    inferred: np.ndarray
    seed: int
    specs: list
    visual_score: float
    visual_passed: bool


def is_tier1_profile(counts: dict[str, int]) -> bool:
    c = normalize_counts(counts)
    optional = c["lavadero"] + c["cochera"] + c["oficina_escritorio"] + c["otros"]
    return (
        c["living_comedor"] == 1
        and 0 <= c["dormitorios"] <= 3
        and 1 <= c["banos"] <= 2
        and c["cocina"] in (0, 1)
        and optional <= 2
        and c["otros"] <= 1
    )


def tier1_profiles() -> list[dict[str, int]]:
    return [counts for counts in enumerate_supported_profiles() if is_tier1_profile(counts)]


def load_poc_profiles(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("profiles") or [])


def _score_layout(
    struct: np.ndarray,
    rooms: np.ndarray,
    inferred: np.ndarray,
    specs: list,
    *,
    review_tmp: Path,
    skip_review_planner: bool,
) -> tuple[float, bool, bool]:
    metadata = build_rooms_metadata(specs)
    visual = score_visual_quality(struct, rooms, metadata)
    if review_blocking_errors(struct):
        return visual.score, False, False
    payload_errors = validate_procedural_payload(
        {
            "struct": struct.astype(int).tolist(),
            "rooms": rooms.astype(int).tolist(),
            "rooms_inferred": inferred.astype(int).tolist(),
            "rooms_metadata": metadata,
        }
    )
    if payload_errors:
        return visual.score, False, visual.passed
    if not skip_review_planner:
        errors = materialized_review_blocking_errors(
            struct.astype(int).tolist(),
            rooms.astype(int).tolist(),
            inferred.astype(int).tolist(),
            cell_size_m=0.05,
            tmp_dir=review_tmp,
        )
        if errors:
            return visual.score, False, visual.passed
    return visual.score, True, visual.passed


def collect_candidates_for_profile(
    counts: dict[str, int],
    profile_index: int,
    *,
    review_tmp: Path,
    skip_review_planner: bool = False,
    resplan_source: Path | None = None,
    approaches: tuple[LayoutApproach, ...] = ("module", "graph_first", "box_legacy"),
    max_per_approach: int = 8,
) -> list[LayoutCandidate]:
    collected: list[LayoutCandidate] = []
    start = profile_seed(profile_index, 1)

    if "module" in approaches:
        for struct, rooms, inferred, seed, specs, _ in generate_module_variants(
            counts, count=max_per_approach, start_seed=start
        ):
            score, valid, visual_passed = _score_layout(
                struct, rooms, inferred, specs, review_tmp=review_tmp, skip_review_planner=skip_review_planner
            )
            if valid:
                collected.append(
                    LayoutCandidate("module", struct, rooms, inferred, seed, specs, score, visual_passed)
                )

    if "graph_first" in approaches:
        for struct, rooms, inferred, seed, specs, _ in generate_graph_first_variants(
            counts, count=max_per_approach, start_seed=start + 100
        ):
            score, valid, visual_passed = _score_layout(
                struct, rooms, inferred, specs, review_tmp=review_tmp, skip_review_planner=skip_review_planner
            )
            if valid:
                collected.append(
                    LayoutCandidate("graph_first", struct, rooms, inferred, seed, specs, score, visual_passed)
                )

    if "box_legacy" in approaches:
        for struct, rooms, inferred, seed, specs, _ in generate_distinct_layouts(
            counts, count=max_per_approach, start_seed=start + 200
        ):
            score, valid, visual_passed = _score_layout(
                struct, rooms, inferred, specs, review_tmp=review_tmp, skip_review_planner=skip_review_planner
            )
            if valid:
                collected.append(
                    LayoutCandidate("box_legacy", struct, rooms, inferred, seed, specs, score, visual_passed)
                )

    if "resplan" in approaches and resplan_source is not None and resplan_source.is_file():
        from .import_resplan_templates import _build_candidates
        from .resplan_minimal_utils import build_template_matrices, load_resplan_plans

        plans = load_resplan_plans(resplan_source)
        candidates = _build_candidates(plans, resplan_source)
        target = normalize_counts(counts)
        for candidate in candidates:
            if candidate.counts != target:
                continue
            try:
                struct_l, rooms_l, inferred_l = build_template_matrices(candidate.plan)
                struct = np.asarray(struct_l, dtype=np.uint8)
                rooms = np.asarray(rooms_l, dtype=np.int32)
                inferred = np.asarray(inferred_l, dtype=np.int32)
            except Exception:
                continue
            from .generate_procedural_templates import room_specs_from_counts

            specs = room_specs_from_counts(target)
            score, valid, visual_passed = _score_layout(
                struct, rooms, inferred, specs, review_tmp=review_tmp, skip_review_planner=skip_review_planner
            )
            if valid:
                collected.append(
                    LayoutCandidate("resplan", struct, rooms, inferred, 0, specs, score, visual_passed)
                )

    approach_priority = {"module": 0, "graph_first": 1, "resplan": 2, "box_legacy": 9}
    collected.sort(
        key=lambda c: (
            not c.visual_passed,
            -c.visual_score,
            approach_priority.get(c.approach, 5),
        )
    )
    return collected


def select_top_variants(
    candidates: list[LayoutCandidate],
    *,
    count: int = 5,
    require_visual_pass: bool = False,
) -> list[LayoutCandidate]:
    chosen: list[LayoutCandidate] = []
    seen: set[str] = set()
    for candidate in candidates:
        if require_visual_pass and not candidate.visual_passed:
            continue
        checksum = matrix_checksum(candidate.struct, candidate.rooms, candidate.inferred)
        if checksum in seen:
            continue
        seen.add(checksum)
        chosen.append(candidate)
        if len(chosen) >= count:
            break
    return chosen


def write_template_artifacts(
    output_dir: Path,
    counts: dict[str, int],
    variants: list[LayoutCandidate],
    *,
    generator_version: str = GENERATOR_VERSION_TIERED,
) -> list[dict[str, Any]]:
    templates_dir = output_dir / "templates"
    previews_dir = output_dir / "previews"
    templates_dir.mkdir(parents=True, exist_ok=True)
    previews_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []

    for variant_index, candidate in enumerate(variants, start=1):
        template_id = template_id_for_profile(counts, variant_index)
        metadata = build_rooms_metadata(candidate.specs)
        payload = template_payload(
            template_id=template_id,
            label=profile_label(counts),
            environment_counts=counts,
            struct=candidate.struct,
            rooms=candidate.rooms,
            rooms_inferred=candidate.inferred,
            seed=candidate.seed,
            variant_index=variant_index,
            generator_version=generator_version,
            rooms_metadata=metadata,
        )
        payload["layout_approach"] = candidate.approach
        payload["visual_quality_score"] = round(candidate.visual_score, 3)
        payload["source_name"] = "procedural"
        template_path = templates_dir / f"{template_id}.json"
        template_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        write_preview(
            candidate.struct,
            candidate.rooms,
            previews_dir / f"{template_id}.png",
            rooms_metadata=metadata,
        )
        entries.append(
            {
                "template_id": template_id,
                "version": 1,
                "label": payload["label"],
                "preview_image": f"{template_id}.png",
                "environment_counts": counts,
                "variant_index": variant_index,
                "generator_version": generator_version,
                "matrix_checksum": payload["matrix_checksum"],
                "layout_approach": candidate.approach,
                "tier": "tier1" if is_tier1_profile(counts) else "long_tail",
            }
        )
    return entries
