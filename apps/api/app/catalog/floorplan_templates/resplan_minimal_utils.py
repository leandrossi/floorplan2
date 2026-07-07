"""Minimal ResPlan helpers for the offline floorplan template importer.

Adapted from ResPlan's MIT-licensed `resplan_utils.py`:
https://github.com/m-agour/ResPlan
"""

from __future__ import annotations

import json
import math
import pickle
import zipfile
from pathlib import Path
from typing import Any, Iterable

import cv2
import numpy as np
from shapely import affinity
from shapely.geometry import (
    GeometryCollection,
    LineString,
    MultiLineString,
    MultiPolygon,
    Point,
    Polygon,
    shape,
)
from shapely.geometry.base import BaseGeometry

CELL_SIZE_M = 0.05
GRID_SHAPE = [40, 40]
STRUCT_VALUES = {0, 1, 2, 3, 4}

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

ROOM_CATEGORIES = ("living", "kitchen", "bedroom", "bathroom", "storage", "stair", "balcony")
COUNT_CATEGORY_MAP = {
    "bedroom": "dormitorios",
    "bathroom": "banos",
    "kitchen": "cocina",
    "living": "living_comedor",
    "storage": "otros",
    "stair": "otros",
    "balcony": "otros",
}
STRUCT_CATEGORIES = ("wall", "window", "door", "front_door")
NORMALIZED_CATEGORIES = (*ROOM_CATEGORIES, *STRUCT_CATEGORIES)


def normalize_keys(plan: dict[str, Any]) -> dict[str, Any]:
    """Normalize known ResPlan key variants without mutating caller-owned dicts."""
    normalized = dict(plan)
    if "balacony" in normalized and "balcony" not in normalized:
        normalized["balcony"] = normalized.pop("balacony")
    return normalized


def get_geometries(geom_data: Any) -> list[BaseGeometry]:
    """Safely extract individual geometries from Shapely single/multi/collection values."""
    if geom_data is None:
        return []
    if isinstance(geom_data, (Polygon, LineString, Point)):
        return [] if geom_data.is_empty else [geom_data]
    if isinstance(geom_data, (MultiPolygon, MultiLineString, GeometryCollection)):
        return [geom for geom in geom_data.geoms if _is_usable_geometry(geom)]
    if isinstance(geom_data, Iterable) and not isinstance(geom_data, (str, bytes, dict)):
        geometries: list[BaseGeometry] = []
        for item in geom_data:
            geometries.extend(get_geometries(item))
        return geometries
    return []


def load_resplan_plans(source_path: Path) -> list[dict[str, Any]]:
    """Load plans from ResPlan.zip, a PKL export, or a JSON test fixture."""
    source_path = Path(source_path)
    if source_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(source_path) as archive:
            pkl_name = next(
                (name for name in archive.namelist() if name.lower().endswith((".pkl", ".pickle"))),
                None,
            )
            if pkl_name is None:
                raise ValueError(f"No PKL found in {source_path}")
            with archive.open(pkl_name) as handle:
                return _coerce_plan_collection(pickle.load(handle))
    if source_path.suffix.lower() in {".pkl", ".pickle"}:
        with source_path.open("rb") as handle:
            return _coerce_plan_collection(pickle.load(handle))
    if source_path.suffix.lower() == ".json":
        raw = json.loads(source_path.read_text(encoding="utf-8"))
        plans = raw.get("plans", raw) if isinstance(raw, dict) else raw
        return [_coerce_json_plan(plan) for plan in plans]
    raise ValueError(f"Unsupported ResPlan source: {source_path}")


def plan_id(plan: dict[str, Any], fallback_index: int) -> str:
    value = plan.get("source_plan_id") or plan.get("plan_id") or plan.get("id")
    return str(value if value is not None else fallback_index)


def environment_counts(plan: dict[str, Any]) -> dict[str, int]:
    counts = {key: 0 for key in ENVIRONMENT_COUNT_KEYS}
    normalized = normalize_keys(plan)
    for source_key, target_key in COUNT_CATEGORY_MAP.items():
        counts[target_key] += _count_room_parts(normalized.get(source_key))
    return counts


def useful_area(plan: dict[str, Any]) -> float:
    normalized = normalize_keys(plan)
    inner = normalized.get("inner")
    if _is_usable_geometry(inner):
        return float(inner.area)
    return float(
        sum(
            geom.area
            for category in ROOM_CATEGORIES
            for geom in get_geometries(normalized.get(category))
            if isinstance(geom, Polygon)
        )
    )


def build_template_matrices(plan: dict[str, Any]) -> tuple[list[list[int]], list[list[int]], list[list[int]]]:
    normalized_geometries = normalize_plan_geometries(plan)
    rows, cols = GRID_SHAPE
    struct = np.zeros((rows, cols), dtype=np.uint8)
    rooms = np.zeros((rows, cols), dtype=np.int32)

    room_id = 1
    for category in ROOM_CATEGORIES:
        for geom in sorted(normalized_geometries.get(category, []), key=_room_sort_key):
            if not isinstance(geom, Polygon):
                continue
            mask = geometry_to_mask(geom, GRID_SHAPE)
            if not mask.any():
                continue
            struct[mask > 0] = 4
            rooms[mask > 0] = room_id
            room_id += 1

    for geom in normalized_geometries.get("wall", []):
        mask = geometry_to_mask(geom, GRID_SHAPE, line_thickness=1)
        struct[mask > 0] = 1

    for geom in normalized_geometries.get("window", []):
        mask = geometry_to_mask(geom, GRID_SHAPE, line_thickness=1)
        struct[mask > 0] = 2

    for category in ("door", "front_door"):
        for geom in normalized_geometries.get(category, []):
            mask = geometry_to_mask(geom, GRID_SHAPE, line_thickness=1)
            struct[mask > 0] = 3

    rooms[struct != 4] = 0
    rooms_inferred = np.zeros((rows, cols), dtype=np.int32)
    return struct.astype(int).tolist(), rooms.astype(int).tolist(), rooms_inferred.astype(int).tolist()


def normalize_plan_geometries(plan: dict[str, Any], padding: float = 1.0) -> dict[str, list[BaseGeometry]]:
    normalized = normalize_keys(plan)
    geometries_by_category: dict[str, list[BaseGeometry]] = {
        category: [_repair_geometry(geom) for geom in get_geometries(normalized.get(category))]
        for category in NORMALIZED_CATEGORIES
    }
    geometries = [geom for values in geometries_by_category.values() for geom in values if _is_usable_geometry(geom)]
    if not geometries:
        raise ValueError("Plan has no usable geometries")

    min_x = min(geom.bounds[0] for geom in geometries)
    min_y = min(geom.bounds[1] for geom in geometries)
    max_x = max(geom.bounds[2] for geom in geometries)
    max_y = max(geom.bounds[3] for geom in geometries)
    width = max(max_x - min_x, 1e-6)
    height = max(max_y - min_y, 1e-6)

    rows, cols = GRID_SHAPE
    available_w = max(cols - 1 - padding * 2, 1.0)
    available_h = max(rows - 1 - padding * 2, 1.0)
    scale = min(available_w / width, available_h / height)
    scaled_w = width * scale
    scaled_h = height * scale
    offset_x = padding + (available_w - scaled_w) / 2
    offset_y = padding + (available_h - scaled_h) / 2

    transformed: dict[str, list[BaseGeometry]] = {}
    for category, category_geometries in geometries_by_category.items():
        transformed[category] = []
        for geom in category_geometries:
            if not _is_usable_geometry(geom):
                continue
            shifted = affinity.translate(geom, xoff=-min_x, yoff=-min_y)
            scaled = affinity.scale(shifted, xfact=scale, yfact=scale, origin=(0, 0))
            transformed[category].append(affinity.translate(scaled, xoff=offset_x, yoff=offset_y))
    return transformed


def geometry_to_mask(
    geom: BaseGeometry | Iterable[BaseGeometry],
    grid_shape: list[int] | tuple[int, int] = GRID_SHAPE,
    *,
    line_thickness: int = 0,
) -> np.ndarray:
    rows, cols = int(grid_shape[0]), int(grid_shape[1])
    out = np.zeros((rows, cols), dtype=np.uint8)
    if isinstance(geom, Polygon):
        return _polygon_to_mask(geom, (rows, cols), line_thickness=line_thickness)
    if isinstance(geom, MultiPolygon):
        for part in geom.geoms:
            out = np.maximum(out, _polygon_to_mask(part, (rows, cols), line_thickness=line_thickness))
        return out
    if isinstance(geom, LineString):
        return _line_to_mask(geom, (rows, cols), line_thickness=max(1, line_thickness or 1))
    if isinstance(geom, MultiLineString):
        for part in geom.geoms:
            out = np.maximum(out, _line_to_mask(part, (rows, cols), line_thickness=max(1, line_thickness or 1)))
        return out
    if isinstance(geom, Point):
        x, y = _clip_point(geom.x, geom.y, rows, cols)
        cv2.circle(out, (x, y), 1, 255, -1)
        return out
    if isinstance(geom, Iterable):
        for part in geom:
            out = np.maximum(out, geometry_to_mask(part, grid_shape, line_thickness=line_thickness))
    return out


def render_preview_from_matrices(struct: list[list[int]], rooms: list[list[int]], output_path: Path, scale: int = 12) -> None:
    struct_arr = np.asarray(struct, dtype=np.uint8)
    rgb = np.full((*struct_arr.shape, 3), 255, dtype=np.uint8)
    rgb[struct_arr == 4] = [248, 248, 248]
    rgb[struct_arr == 1] = [32, 32, 32]
    rgb[struct_arr == 2] = [170, 170, 170]
    rgb[struct_arr == 3] = [245, 245, 245]

    occupied = struct_arr != 0
    if occupied.any():
        row_idx = np.where(np.any(occupied, axis=1))[0]
        col_idx = np.where(np.any(occupied, axis=0))[0]
        r0 = max(0, int(row_idx[0]) - 2)
        r1 = min(struct_arr.shape[0], int(row_idx[-1]) + 3)
        c0 = max(0, int(col_idx[0]) - 2)
        c1 = min(struct_arr.shape[1], int(col_idx[-1]) + 3)
        rgb = rgb[r0:r1, c0:c1]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    bgr = rgb[:, :, ::-1]
    scaled = cv2.resize(bgr, (max(1, bgr.shape[1] * scale), max(1, bgr.shape[0] * scale)), interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(str(output_path), scaled)


def validate_template_matrices(struct: list[list[int]], rooms: list[list[int]], rooms_inferred: list[list[int]]) -> None:
    expected = tuple(GRID_SHAPE)
    arrays = [np.asarray(matrix) for matrix in (struct, rooms, rooms_inferred)]
    if any(array.shape != expected for array in arrays):
        raise ValueError(f"Template matrices must be {expected}")
    values = set(np.asarray(struct, dtype=int).reshape(-1).tolist())
    if not values.issubset(STRUCT_VALUES):
        raise ValueError(f"Unsupported struct values: {sorted(values - STRUCT_VALUES)}")
    if not np.any(np.asarray(struct) == 1):
        raise ValueError("Template struct must contain at least one wall cell")
    if not np.any(np.asarray(struct) == 4):
        raise ValueError("Template struct must contain at least one interior cell")


def _coerce_plan_collection(raw: Any) -> list[dict[str, Any]]:
    if isinstance(raw, dict):
        if "plans" in raw:
            raw = raw["plans"]
        else:
            return [dict(value, source_plan_id=str(key)) for key, value in raw.items()]
    return [dict(plan) for plan in raw]


def _coerce_json_plan(plan: dict[str, Any]) -> dict[str, Any]:
    coerced = dict(plan)
    geometry = coerced.pop("geometry", None)
    if isinstance(geometry, dict):
        for key, value in geometry.items():
            if value is None:
                continue
            coerced[key] = shape(value)
    return coerced


def _count_room_parts(geom_data: Any) -> int:
    return sum(1 for geom in get_geometries(geom_data) if isinstance(geom, Polygon) and geom.area > 1e-6)


def _repair_geometry(geom: BaseGeometry) -> BaseGeometry:
    if not _is_usable_geometry(geom):
        return geom
    if geom.is_valid:
        return geom
    try:
        repaired = geom.buffer(0)
        return repaired if _is_usable_geometry(repaired) else geom
    except Exception:
        return geom


def _is_usable_geometry(geom: Any) -> bool:
    if geom is None or not isinstance(geom, BaseGeometry) or geom.is_empty:
        return False
    try:
        return all(math.isfinite(value) for value in geom.bounds)
    except Exception:
        return False


def _polygon_to_mask(poly: Polygon, shape_: tuple[int, int], *, line_thickness: int = 0) -> np.ndarray:
    rows, cols = shape_
    img = np.zeros((rows, cols), dtype=np.uint8)
    points = _coords_to_points(poly.exterior.coords, rows, cols)
    if line_thickness > 0:
        cv2.polylines(img, [points], isClosed=True, color=255, thickness=max(1, line_thickness))
    else:
        cv2.fillPoly(img, [points], color=255)
    for interior in poly.interiors:
        interior_points = _coords_to_points(interior.coords, rows, cols)
        if line_thickness > 0:
            cv2.polylines(img, [interior_points], isClosed=True, color=0, thickness=max(1, line_thickness))
        else:
            cv2.fillPoly(img, [interior_points], color=0)
    return img


def _line_to_mask(line: LineString, shape_: tuple[int, int], *, line_thickness: int = 1) -> np.ndarray:
    rows, cols = shape_
    img = np.zeros((rows, cols), dtype=np.uint8)
    points = _coords_to_points(line.coords, rows, cols)
    cv2.polylines(img, [points], isClosed=False, color=255, thickness=max(1, line_thickness))
    return img


def _coords_to_points(coords: Any, rows: int, cols: int) -> np.ndarray:
    return np.asarray([_clip_point(x, y, rows, cols) for x, y in coords], dtype=np.int32)


def _clip_point(x_value: float, y_value: float, rows: int, cols: int) -> tuple[int, int]:
    x = min(max(int(round(x_value)), 0), cols - 1)
    y = min(max(int(round(y_value)), 0), rows - 1)
    return x, y


def _room_sort_key(geom: BaseGeometry) -> tuple[float, float, float]:
    min_x, min_y, _max_x, _max_y = geom.bounds
    return (round(min_y, 6), round(min_x, 6), -round(float(getattr(geom, "area", 0.0)), 6))
