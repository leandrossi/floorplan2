"""
Blank-canvas floorplan helpers: blank grid, normalization, door-based scale, step04 artifacts.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from final_step04_build_matrix_csv import (
    _label_inferred_interior_components,
    _seal_exterior_interior_boundary,
)
from opening_adjacency import enforce_opening_adjacency, iter_opening_cc_boxes
from pipeline_common import DEFAULT_CONFIG, load_config, save_json, save_matrix_png
from review_bundle_io import write_review_bundle

_STRUCT_EXTERIOR = 0
_STRUCT_DOOR = 3
_STRUCT_INTERIOR = 4

CANVAS_PRESETS: dict[str, tuple[int, int]] = {
    "small": (60, 60),
    "medium": (80, 80),
    "large": (100, 100),
}

DRAWN_PIPELINE_VERSION = "drawn"


def make_blank_struct(rows: int, cols: int) -> np.ndarray:
    """Exterior grid with a one-cell border; inner area is exterior (0) ready to paint."""
    inner_rows = max(1, int(rows))
    inner_cols = max(1, int(cols))
    struct = np.zeros((inner_rows + 2, inner_cols + 2), dtype=np.uint8)
    return struct


def _synthetic_room_and_free_pref(struct: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    room = np.zeros_like(struct, dtype=np.int32)
    free_pref = np.where(struct == _STRUCT_INTERIOR, _STRUCT_INTERIOR, _STRUCT_EXTERIOR).astype(np.uint8)
    return room, free_pref


def normalize_drawn_struct(
    struct: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Apply step04 hardening without changing grid dimensions (no border padding).
    Returns (struct, rooms_zeros, rooms_inferred).
    """
    struct_out = np.asarray(struct, dtype=np.uint8).copy()
    room_out, free_pref = _synthetic_room_and_free_pref(struct_out)
    enforce_opening_adjacency(struct_out, free_pref)
    _seal_exterior_interior_boundary(struct_out)
    _seal_diagonal_corners(struct_out)
    inferred_mask, _ = _label_inferred_interior_components(struct_out, room_out)
    return struct_out, room_out, inferred_mask


def _seal_diagonal_corners(struct_out: np.ndarray) -> np.ndarray:
    """
    Close diagonal gaps left after orthogonal sealing so drawn rooms render as
    complete squares. Any exterior cell (0) only diagonally adjacent to an
    interior cell (4) becomes wall (1), filling the open corners.
    """
    is_interior = struct_out == 4
    is_exterior = struct_out == 0

    diag_interior = np.zeros_like(is_interior, dtype=bool)
    diag_interior[1:, 1:] |= is_interior[:-1, :-1]
    diag_interior[1:, :-1] |= is_interior[:-1, 1:]
    diag_interior[:-1, 1:] |= is_interior[1:, :-1]
    diag_interior[:-1, :-1] |= is_interior[1:, 1:]

    sealed = is_exterior & diag_interior
    struct_out[sealed] = 1
    return sealed


def door_span_cells(struct: np.ndarray) -> list[int]:
    spans: list[int] = []
    for _cc, y0, y1, x0, x1 in iter_opening_cc_boxes(np.asarray(struct, dtype=np.uint8), _STRUCT_DOOR):
        bh = y1 - y0 + 1
        bw = x1 - x0 + 1
        spans.append(max(bh, bw))
    return spans


def cell_size_from_doors(
    struct: np.ndarray,
    *,
    reference_door_width_m: float,
    fallback_cell_size_m: float,
) -> float:
    spans = door_span_cells(struct)
    if not spans:
        return float(fallback_cell_size_m)
    median_span = float(np.median(np.array(spans, dtype=np.float64)))
    return float(reference_door_width_m) / max(1.0, median_span)


def estimate_footprint_m(struct: np.ndarray, cell_size_m: float) -> tuple[float, float]:
    h, w = struct.shape
    return round(h * cell_size_m, 2), round(w * cell_size_m, 2)


def load_matrix_config(config_path: Path | None = None) -> tuple[float, float]:
    cfg = load_config(config_path)
    mx = cfg.get("matrix") or {}
    cell_cm = float(mx.get("cell_size_cm", 5))
    reference_door_width_m = float(mx.get("reference_door_width_m", 0.9))
    return cell_cm / 100.0, reference_door_width_m


def write_drawn_step04(
    step04_dir: Path,
    struct: np.ndarray,
    *,
    cell_size_m: float | None = None,
    config_path: Path | None = None,
    security_level: str = "optimal",
) -> dict[str, object]:
    """Normalize struct, persist step04 npy/json artifacts, return metadata for API."""
    fallback_cell_size_m, reference_door_width_m = load_matrix_config(config_path)
    struct_out, room_out, inferred_mask = normalize_drawn_struct(struct)
    effective_cell_size_m = cell_size_from_doors(
        struct_out,
        reference_door_width_m=reference_door_width_m,
        fallback_cell_size_m=fallback_cell_size_m,
    )
    if cell_size_m is not None:
        effective_cell_size_m = float(cell_size_m)

    step04_dir.mkdir(parents=True, exist_ok=True)
    np.save(step04_dir / "final_structure_matrix.npy", struct_out)
    np.save(step04_dir / "final_rooms_matrix.npy", room_out)
    np.save(step04_dir / "final_rooms_inferred_mask.npy", inferred_mask)

    s_colors = {
        0: (200, 200, 255),
        1: (40, 40, 40),
        2: (0, 180, 255),
        3: (0, 100, 0),
        4: (255, 220, 180),
    }
    preview_path = step04_dir / "floor_like_preview.png"
    save_matrix_png(struct_out, preview_path, s_colors)

    bundle_path = write_review_bundle(
        step04_dir,
        config_path or DEFAULT_CONFIG,
        security_level=security_level,
        cell_size_m=effective_cell_size_m,
    )
    width_m, height_m = estimate_footprint_m(struct_out, effective_cell_size_m)
    meta = {
        "bundle_path": str(bundle_path),
        "preview_path": str(preview_path),
        "cell_size_m": effective_cell_size_m,
        "grid_shape": [int(struct_out.shape[0]), int(struct_out.shape[1])],
        "estimated_width_m": width_m,
        "estimated_height_m": height_m,
        "door_spans_cells": door_span_cells(struct_out),
    }
    save_json(step04_dir / "drawn_metadata.json", meta)
    return meta
