"""CubiCasa5K local floor plan search with in-memory index cache.

Dataset license: CC BY-NC 4.0 — confirm commercial use before production deployment.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from app.catalog.floorplan_templates.cubicasa_dataset_poc import (
    CubiCasaPlan,
    CubiCasaSearchSummary,
    index_cubicasa_dataset,
    rank_cubicasa_plans,
    rank_cubicasa_plans_by_floor_profiles,
)

PREVIEW_FILENAMES = ("F1_scaled.png", "F1_original.png")

_index_cache: tuple[Path, float, list[CubiCasaPlan]] | None = None


def clear_index_cache() -> None:
    global _index_cache
    _index_cache = None


def _directory_signature(data_root: Path) -> float:
    latest = data_root.stat().st_mtime
    for dirpath, _dirnames, filenames in os.walk(data_root):
        for filename in filenames:
            if filename == "model.svg":
                path = Path(dirpath) / filename
                latest = max(latest, path.stat().st_mtime)
    return latest


def get_index(data_root: Path) -> list[CubiCasaPlan]:
    global _index_cache
    resolved = data_root.resolve()
    signature = _directory_signature(resolved)
    if _index_cache is not None and _index_cache[0] == resolved and _index_cache[1] == signature:
        return _index_cache[2]
    plans = index_cubicasa_dataset(resolved)
    _index_cache = (resolved, signature, plans)
    return plans


def search_plans(
    data_root: Path,
    floor_profiles: list[dict[str, Any]],
    *,
    limit: int = 10,
    exact_only: bool = True,
) -> CubiCasaSearchSummary:
    plans = get_index(data_root)
    if len(floor_profiles) == 1:
        return rank_cubicasa_plans(plans, floor_profiles[0], limit=limit, exact_only=exact_only)
    return rank_cubicasa_plans_by_floor_profiles(
        plans,
        floor_profiles,
        limit=limit,
        exact_only=exact_only,
    )


def resolve_sample_preview_path(data_root: Path, sample_id: str, floor: int = 1) -> Path:
    if not sample_id or ".." in sample_id.split("/") or sample_id.startswith(("/", "\\")):
        raise ValueError("Invalid sample id.")
    if floor < 1:
        raise ValueError("Invalid floor index.")
    resolved_root = data_root.resolve()
    sample_dir = (resolved_root / sample_id).resolve()
    if not str(sample_dir).startswith(str(resolved_root)):
        raise ValueError("Invalid sample id.")
    filenames = (f"F{floor}_scaled.png", f"F{floor}_original.png")
    if floor == 1:
        filenames = (*filenames, *PREVIEW_FILENAMES)
    for filename in filenames:
        preview_path = sample_dir / filename
        if preview_path.is_file():
            return preview_path
    raise FileNotFoundError(f"Preview not found for sample {sample_id} floor {floor}.")


def preview_url_for_sample(sample_id: str, floor: int = 1) -> str:
    from urllib.parse import quote

    base = f"/api/cubicasa-floorplans/{quote(sample_id, safe='')}/preview"
    if floor == 1:
        return base
    return f"{base}?floor={floor}"
