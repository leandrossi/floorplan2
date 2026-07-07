"""Isolated CubiCasa5K dataset search proof of concept.

This script does not touch the production template catalog or database. It scans
a local CubiCasa5K dataset folder, derives environment counts from each
`model.svg`, and ranks samples against requested counts.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.request import urlopen
from xml.etree import ElementTree

ENVIRONMENT_COUNT_KEYS = (
    "dormitorios",
    "banos",
    "cocina",
    "living_comedor",
    "lavadero",
    "cochera",
    "oficina_escritorio",
    "otros",
)

GROUND_FLOOR_MATCH_KEYS = ENVIRONMENT_COUNT_KEYS
UPPER_FLOOR_MATCH_KEYS = ("dormitorios", "banos", "oficina_escritorio")

MATCH_WEIGHTS: dict[str, int] = {
    "dormitorios": 3,
    "banos": 3,
    "cocina": 2,
    "living_comedor": 2,
    "lavadero": 1,
    "cochera": 1,
    "oficina_escritorio": 1,
    "otros": 1,
}

ROOM_TYPE_TO_COUNT_KEY = {
    "Bath": "banos",
    "Sauna": "banos",
    "Bedroom": "dormitorios",
    "Kitchen": "cocina",
    "LivingRoom": "living_comedor",
    "Lounge": "living_comedor",
    "Dining": "living_comedor",
    "EatingArea": "living_comedor",
    "Utility": "lavadero",
    "ServiceRoom": "lavadero",
    "Garage": "cochera",
    "CarPort": "cochera",
    "Office": "oficina_escritorio",
    "Library": "oficina_escritorio",
    "Den": "oficina_escritorio",
}

IGNORED_SPACE_TYPES = {
    "Background",
    "Below150cm",
    "DraughtLobby",
    "Elevated",
    "Elevator",
    "Entry",
    "Hall",
    "HallWay",
    "OpenToBelow",
    "Outdoor",
    "Railing",
    "Skylights",
    "StairWell",
    "Undefined",
    "Wall",
}

PREVIEW_FILENAMES = ("F1_scaled.png", "F1_original.png")
SVG_FILENAME = "model.svg"
MEGASTEP_SVG_CACHE_URL = "https://www.dropbox.com/s/iblduqobhqomz4g/cubicasa-svgs.json.gzip?raw=1"


@dataclass(frozen=True)
class CubiCasaPlan:
    sample_id: str
    sample_dir: Path | None
    svg_path: Path | None
    preview_path: Path | None
    counts: dict[str, int]
    space_types: tuple[str, ...]
    floor_count: int = 1
    counts_by_floor: tuple[dict[str, int], ...] = ()


@dataclass(frozen=True)
class CubiCasaSearchResult:
    plan: CubiCasaPlan
    distance: int
    matched_count_fields: int
    match_quality: str
    match_explanation: str


@dataclass(frozen=True)
class CubiCasaSearchSummary:
    candidates: list[CubiCasaSearchResult]
    total_candidates_found: int
    limit: int


def normalize_counts(raw_counts: dict[str, Any]) -> dict[str, int]:
    return {key: max(0, int(raw_counts.get(key, 0) or 0)) for key in ENVIRONMENT_COUNT_KEYS}


def match_keys_for_floor(floor_index: int) -> tuple[str, ...]:
    return GROUND_FLOOR_MATCH_KEYS if floor_index == 0 else UPPER_FLOOR_MATCH_KEYS


def weighted_distance(
    requested: dict[str, int],
    candidate: dict[str, int],
    *,
    keys: tuple[str, ...] = ENVIRONMENT_COUNT_KEYS,
) -> int:
    requested_counts = normalize_counts(requested)
    candidate_counts = normalize_counts(candidate)
    return sum(
        MATCH_WEIGHTS[key] * abs(requested_counts[key] - candidate_counts[key])
        for key in keys
    )


def exact_match_count(
    requested: dict[str, int],
    candidate: dict[str, int],
    *,
    keys: tuple[str, ...] = ENVIRONMENT_COUNT_KEYS,
) -> int:
    requested_counts = normalize_counts(requested)
    candidate_counts = normalize_counts(candidate)
    return sum(1 for key in keys if requested_counts[key] == candidate_counts[key])


def match_explanation(
    requested: dict[str, int],
    candidate: dict[str, int],
    *,
    keys: tuple[str, ...] = ENVIRONMENT_COUNT_KEYS,
) -> str:
    requested_counts = normalize_counts(requested)
    candidate_counts = normalize_counts(candidate)
    labels = {
        "dormitorios": "dormitorios",
        "banos": "banos",
        "cocina": "cocina",
        "living_comedor": "living/comedor",
        "lavadero": "lavadero",
        "cochera": "cochera",
        "oficina_escritorio": "oficina",
        "otros": "otros",
    }
    diffs = [
        f"{labels[key]} {candidate_counts[key]} vs {requested_counts[key]} pedidos"
        for key in keys
        if requested_counts[key] != candidate_counts[key]
    ]
    if not diffs:
        return "Coincidencia exacta con los ambientes solicitados."
    return "Difiere en " + ", ".join(diffs[:4]) + "."


def match_quality(distance: int, exact_count: int) -> str:
    if distance == 0:
        return "exact"
    if exact_count >= 4:
        return "very_close"
    return "close"


def parse_cubicasa_svg_counts(svg_path: Path) -> tuple[dict[str, int], tuple[str, ...]]:
    profile = parse_cubicasa_svg_floor_profile(svg_path.read_text(encoding="utf-8"))
    return profile.counts, profile.space_types


def parse_cubicasa_svg_text_counts(svg_text: str) -> tuple[dict[str, int], tuple[str, ...]]:
    profile = parse_cubicasa_svg_floor_profile(svg_text)
    return profile.counts, profile.space_types


@dataclass(frozen=True)
class CubiCasaFloorProfile:
    floor_count: int
    counts_by_floor: tuple[dict[str, int], ...]
    space_types: tuple[str, ...]

    @property
    def counts(self) -> dict[str, int]:
        return self.counts_by_floor[0] if self.counts_by_floor else {key: 0 for key in ENVIRONMENT_COUNT_KEYS}


def parse_cubicasa_svg_floor_profile(svg_text: str) -> CubiCasaFloorProfile:
    root = ElementTree.fromstring(svg_text)
    floor_groups: list[tuple[int, Any]] = []
    for element in root.iter():
        class_name = element.attrib.get("class", "")
        if "Floorplan Floor-" not in class_name:
            continue
        floor_num = _floor_number_from_class_name(class_name)
        if floor_num is not None:
            floor_groups.append((floor_num, element))

    if not floor_groups:
        space_types: list[str] = []
        for element in root.iter():
            class_name = element.attrib.get("class", "")
            if "Space " not in class_name:
                continue
            room_type = _space_type_from_class_name(class_name)
            if room_type:
                space_types.append(room_type)
        counts = counts_from_space_types(space_types)
        return CubiCasaFloorProfile(
            floor_count=1,
            counts_by_floor=(counts,),
            space_types=tuple(space_types),
        )

    floor_groups.sort(key=lambda item: item[0])
    counts_by_floor: list[dict[str, int]] = []
    all_space_types: list[str] = []
    for _floor_num, group in floor_groups:
        floor_space_types: list[str] = []
        for element in group.iter():
            class_name = element.attrib.get("class", "")
            if "Space " not in class_name:
                continue
            room_type = _space_type_from_class_name(class_name)
            if room_type:
                floor_space_types.append(room_type)
        counts_by_floor.append(counts_from_space_types(floor_space_types))
        all_space_types.extend(floor_space_types)

    return CubiCasaFloorProfile(
        floor_count=len(counts_by_floor),
        counts_by_floor=tuple(counts_by_floor),
        space_types=tuple(all_space_types),
    )


def counts_from_space_types(space_types: list[str]) -> dict[str, int]:
    counts = {key: 0 for key in ENVIRONMENT_COUNT_KEYS}
    for room_type in space_types:
        count_key = ROOM_TYPE_TO_COUNT_KEY.get(room_type)
        if count_key is None:
            if room_type not in IGNORED_SPACE_TYPES:
                counts["otros"] += 1
            continue
        if count_key in {"cocina", "living_comedor"}:
            counts[count_key] = 1
        else:
            counts[count_key] += 1
    return counts


def index_cubicasa_dataset(
    data_root: Path,
    *,
    split_file: Path | None = None,
    scan_limit: int | None = None,
) -> list[CubiCasaPlan]:
    data_root = data_root.resolve()
    sample_dirs = _sample_dirs(data_root, split_file=split_file)
    plans: list[CubiCasaPlan] = []
    for sample_dir in sample_dirs:
        if scan_limit is not None and len(plans) >= scan_limit:
            break
        svg_path = sample_dir / SVG_FILENAME
        if not svg_path.is_file():
            continue
        profile = parse_cubicasa_svg_floor_profile(svg_path.read_text(encoding="utf-8"))
        plans.append(
            CubiCasaPlan(
                sample_id=_sample_id(data_root, sample_dir),
                sample_dir=sample_dir,
                svg_path=svg_path,
                preview_path=_preview_path(sample_dir),
                counts=profile.counts,
                space_types=profile.space_types,
                floor_count=profile.floor_count,
                counts_by_floor=profile.counts_by_floor,
            )
        )
    return plans


def search_cubicasa_dataset(
    data_root: Path,
    requested_counts: dict[str, Any],
    *,
    split_file: Path | None = None,
    limit: int = 5,
    scan_limit: int | None = None,
    exact_only: bool = False,
) -> list[CubiCasaSearchResult]:
    return search_cubicasa_dataset_summary(
        data_root,
        requested_counts,
        split_file=split_file,
        limit=limit,
        scan_limit=scan_limit,
        exact_only=exact_only,
    ).candidates


def search_cubicasa_dataset_summary(
    data_root: Path,
    requested_counts: dict[str, Any],
    *,
    split_file: Path | None = None,
    limit: int = 5,
    scan_limit: int | None = None,
    exact_only: bool = False,
) -> CubiCasaSearchSummary:
    plans = index_cubicasa_dataset(data_root, split_file=split_file, scan_limit=scan_limit)
    return _rank_plans(plans, requested_counts, limit=limit, exact_only=exact_only)


def search_cubicasa_svg_cache(
    cache_source: str,
    requested_counts: dict[str, Any],
    *,
    limit: int = 5,
    scan_limit: int | None = None,
    exact_only: bool = False,
) -> list[CubiCasaSearchResult]:
    return search_cubicasa_svg_cache_summary(
        cache_source,
        requested_counts,
        limit=limit,
        scan_limit=scan_limit,
        exact_only=exact_only,
    ).candidates


def search_cubicasa_svg_cache_summary(
    cache_source: str,
    requested_counts: dict[str, Any],
    *,
    limit: int = 5,
    scan_limit: int | None = None,
    exact_only: bool = False,
) -> CubiCasaSearchSummary:
    plans = index_cubicasa_svg_cache(cache_source, scan_limit=scan_limit)
    return _rank_plans(plans, requested_counts, limit=limit, exact_only=exact_only)


def index_cubicasa_svg_cache(cache_source: str, *, scan_limit: int | None = None) -> list[CubiCasaPlan]:
    raw = _read_cache_source(cache_source)
    doc = json.loads(gzip.decompress(raw).decode("utf-8"))
    rows = _rows_from_pandas_json(doc)
    plans: list[CubiCasaPlan] = []
    for row in rows:
        if scan_limit is not None and len(plans) >= scan_limit:
            break
        svg_text = str(row.get("svg") or "")
        if not svg_text.strip():
            continue
        profile = parse_cubicasa_svg_floor_profile(svg_text)
        sample_id = str(row.get("path") or row.get("id") or f"cache-row-{len(plans)}")
        plans.append(
            CubiCasaPlan(
                sample_id=sample_id,
                sample_dir=None,
                svg_path=None,
                preview_path=None,
                counts=profile.counts,
                space_types=profile.space_types,
                floor_count=profile.floor_count,
                counts_by_floor=profile.counts_by_floor,
            )
        )
    return plans


def rank_cubicasa_plans(
    plans: list[CubiCasaPlan],
    requested_counts: dict[str, Any],
    *,
    limit: int = 5,
    exact_only: bool = False,
) -> CubiCasaSearchSummary:
    return rank_cubicasa_plans_by_floor_profiles(
        plans,
        [requested_counts],
        limit=limit,
        exact_only=exact_only,
    )


def rank_cubicasa_plans_by_floor_profiles(
    plans: list[CubiCasaPlan],
    floor_profiles: list[dict[str, Any]],
    *,
    limit: int = 5,
    exact_only: bool = False,
) -> CubiCasaSearchSummary:
    return _rank_plans_by_floor_profiles(plans, floor_profiles, limit=limit, exact_only=exact_only)


def _rank_plans(
    plans: list[CubiCasaPlan],
    requested_counts: dict[str, Any],
    *,
    limit: int,
    exact_only: bool,
) -> CubiCasaSearchSummary:
    return _rank_plans_by_floor_profiles(plans, [requested_counts], limit=limit, exact_only=exact_only)


def _rank_plans_by_floor_profiles(
    plans: list[CubiCasaPlan],
    floor_profiles: list[dict[str, Any]],
    *,
    limit: int,
    exact_only: bool,
) -> CubiCasaSearchSummary:
    requested_profiles = [normalize_counts(profile) for profile in floor_profiles]
    profile_count = len(requested_profiles)
    results: list[CubiCasaSearchResult] = []
    for plan in plans:
        if plan.floor_count != profile_count:
            continue
        plan_counts = plan.counts_by_floor or (plan.counts,)
        if len(plan_counts) != profile_count:
            continue
        total_distance = 0
        total_exact = 0
        explanations: list[str] = []
        for index, requested in enumerate(requested_profiles):
            candidate_counts = plan_counts[index]
            keys = match_keys_for_floor(index)
            distance = weighted_distance(requested, candidate_counts, keys=keys)
            total_distance += distance
            total_exact += exact_match_count(requested, candidate_counts, keys=keys)
            if distance != 0:
                explanations.append(match_explanation(requested, candidate_counts, keys=keys))
        if exact_only and total_distance != 0:
            continue
        explanation = (
            "Coincidencia exacta con los ambientes solicitados."
            if total_distance == 0
            else "Difiere en " + "; ".join(explanations[:2]) + "."
        )
        results.append(
            CubiCasaSearchResult(
                plan=plan,
                distance=total_distance,
                matched_count_fields=total_exact,
                match_quality=match_quality(total_distance, total_exact),
                match_explanation=explanation,
            )
        )
    results.sort(key=lambda result: (result.distance, -result.matched_count_fields, result.plan.sample_id))
    return CubiCasaSearchSummary(
        candidates=results[:limit],
        total_candidates_found=len(results),
        limit=limit,
    )


def _read_cache_source(cache_source: str) -> bytes:
    if cache_source.startswith(("http://", "https://")):
        with urlopen(cache_source, timeout=60) as response:
            return response.read()
    return Path(cache_source).read_bytes()


def _rows_from_pandas_json(doc: Any) -> list[dict[str, Any]]:
    if isinstance(doc, list):
        return [row for row in doc if isinstance(row, dict)]
    if not isinstance(doc, dict):
        return []

    if isinstance(doc.get("svg"), dict):
        indices = sorted(doc["svg"], key=lambda value: int(value) if str(value).isdigit() else str(value))
        rows: list[dict[str, Any]] = []
        for index in indices:
            rows.append(
                {
                    key: value.get(index)
                    for key, value in doc.items()
                    if isinstance(value, dict)
                }
            )
        return rows

    if "rows" in doc and isinstance(doc["rows"], list):
        return [row for row in doc["rows"] if isinstance(row, dict)]
    return []


def write_search_output(
    results: list[CubiCasaSearchResult],
    *,
    requested_counts: dict[str, Any],
    output_dir: Path,
    copy_previews: bool = True,
    total_candidates_found: int | None = None,
    limit: int | None = None,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    previews_dir = output_dir / "previews"
    if copy_previews:
        previews_dir.mkdir(parents=True, exist_ok=True)

    payload = {
        "source_name": "CubiCasa5K",
        "source_url": "https://github.com/CubiCasa/CubiCasa5k",
        "license_notes": "CC BY-NC 4.0. Use only where non-commercial dataset constraints are acceptable.",
        "requested_counts": normalize_counts(requested_counts),
        "limit": limit,
        "total_candidates_found": total_candidates_found if total_candidates_found is not None else len(results),
        "variants_returned": len(results),
        "candidates": [
            _result_payload(result, output_dir=output_dir, previews_dir=previews_dir, copy_preview=copy_previews)
            for result in results
        ],
    }
    output_path = output_dir / "matches.json"
    output_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return output_path


def _result_payload(
    result: CubiCasaSearchResult,
    *,
    output_dir: Path,
    previews_dir: Path,
    copy_preview: bool,
) -> dict[str, Any]:
    preview_output_path: Path | None = None
    if copy_preview and result.plan.preview_path is not None and result.plan.preview_path.is_file():
        preview_output_path = previews_dir / f"{_slugify(result.plan.sample_id)}.png"
        shutil.copy2(result.plan.preview_path, preview_output_path)

    return {
        "sample_id": result.plan.sample_id,
        "environment_counts": result.plan.counts,
        "distance": result.distance,
        "matched_count_fields": result.matched_count_fields,
        "total_count_fields": len(ENVIRONMENT_COUNT_KEYS),
        "match_quality": result.match_quality,
        "match_explanation": result.match_explanation,
        "space_types": sorted(set(result.plan.space_types)),
        "svg_path": str(result.plan.svg_path) if result.plan.svg_path else None,
        "source_preview_path": str(result.plan.preview_path) if result.plan.preview_path else None,
        "copied_preview_path": str(preview_output_path.relative_to(output_dir)) if preview_output_path else None,
    }


def _sample_dirs(data_root: Path, *, split_file: Path | None) -> list[Path]:
    if split_file is None:
        return sorted(path.parent for path in data_root.rglob(SVG_FILENAME))

    resolved_split = split_file if split_file.is_absolute() else data_root / split_file
    entries = [
        line.strip()
        for line in resolved_split.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    return [data_root / entry for entry in entries]


def _floor_number_from_class_name(class_name: str) -> int | None:
    for part in class_name.split():
        if part.startswith("Floor-"):
            try:
                return int(part.split("-", 1)[1])
            except (ValueError, IndexError):
                return None
    return None


def _space_type_from_class_name(class_name: str) -> str | None:
    parts = class_name.split()
    try:
        space_index = parts.index("Space")
    except ValueError:
        return None
    if space_index + 1 >= len(parts):
        return None
    return parts[space_index + 1]


def _preview_path(sample_dir: Path) -> Path | None:
    for filename in PREVIEW_FILENAMES:
        candidate = sample_dir / filename
        if candidate.is_file():
            return candidate
    return None


def _sample_id(data_root: Path, sample_dir: Path) -> str:
    try:
        return sample_dir.relative_to(data_root).as_posix()
    except ValueError:
        return sample_dir.name


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_.-]+", "-", value).strip("-")
    return slug or "cubicasa-sample"


def _requested_counts_from_args(args: argparse.Namespace) -> dict[str, int]:
    return {
        "dormitorios": args.dormitorios,
        "banos": args.banos,
        "cocina": args.cocina,
        "living_comedor": args.living_comedor,
        "lavadero": args.lavadero,
        "cochera": args.cochera,
        "oficina_escritorio": args.oficina_escritorio,
        "otros": args.otros,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Search CubiCasa5K samples by environment counts.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--data-root", type=Path, help="Extracted CubiCasa5K data directory.")
    source.add_argument(
        "--svg-cache-path",
        type=Path,
        help="Local gzip JSON cache with CubiCasa SVG rows.",
    )
    source.add_argument(
        "--svg-cache-url",
        default=None,
        help="Remote gzip JSON cache with CubiCasa SVG rows.",
    )
    source.add_argument(
        "--megastep-svg-cache",
        action="store_true",
        help="Use Megastep's CubiCasa SVG cache URL instead of the 5GB Zenodo ZIP.",
    )
    parser.add_argument("--split-file", type=Path, help="Optional CubiCasa split file, e.g. train.txt.")
    parser.add_argument("--output-dir", type=Path, help="Optional directory for matches.json and copied previews.")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--scan-limit", type=int, help="Optional cap for fast smoke tests.")
    parser.add_argument("--exact-only", action="store_true", help="Return only samples with distance 0.")
    parser.add_argument("--no-copy-previews", action="store_true")
    parser.add_argument("--dormitorios", type=int, default=2)
    parser.add_argument("--banos", type=int, default=1)
    parser.add_argument("--cocina", type=int, default=1)
    parser.add_argument("--living-comedor", dest="living_comedor", type=int, default=1)
    parser.add_argument("--lavadero", type=int, default=0)
    parser.add_argument("--cochera", type=int, default=0)
    parser.add_argument("--oficina-escritorio", dest="oficina_escritorio", type=int, default=0)
    parser.add_argument("--otros", type=int, default=0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    requested_counts = _requested_counts_from_args(args)
    if args.data_root:
        summary = search_cubicasa_dataset_summary(
            args.data_root,
            requested_counts,
            split_file=args.split_file,
            limit=args.limit,
            scan_limit=args.scan_limit,
            exact_only=args.exact_only,
        )
    else:
        cache_source = MEGASTEP_SVG_CACHE_URL if args.megastep_svg_cache else str(args.svg_cache_path or args.svg_cache_url)
        summary = search_cubicasa_svg_cache_summary(
            cache_source,
            requested_counts,
            limit=args.limit,
            scan_limit=args.scan_limit,
            exact_only=args.exact_only,
        )
    results = summary.candidates

    if args.output_dir:
        output_path = write_search_output(
            results,
            requested_counts=requested_counts,
            output_dir=args.output_dir,
            copy_previews=bool(args.data_root) and not args.no_copy_previews,
            total_candidates_found=summary.total_candidates_found,
            limit=summary.limit,
        )
        print(f"Wrote {len(results)} CubiCasa matches to {output_path}")
    else:
        print(
            json.dumps(
                {
                    "requested_counts": normalize_counts(requested_counts),
                    "limit": summary.limit,
                    "total_candidates_found": summary.total_candidates_found,
                    "variants_returned": len(results),
                    "candidates": [
                        _result_payload(result, output_dir=Path("."), previews_dir=Path("."), copy_preview=False)
                        for result in results
                    ],
                },
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
