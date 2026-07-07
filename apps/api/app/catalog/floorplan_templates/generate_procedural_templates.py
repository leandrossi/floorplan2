"""Offline procedural floorplan template generator (valid-by-construction layouts)."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np

from .resplan_minimal_utils import CELL_SIZE_M, ENVIRONMENT_COUNT_KEYS, GRID_SHAPE
from .template_validation import matrix_checksum, review_blocking_errors

_EXTERIOR = 0
_WALL = 1
_WINDOW = 2
_DOOR = 3
_INTERIOR = 4

GRID_ROWS, GRID_COLS = GRID_SHAPE
GENERATOR_VERSION_DEFAULT = "procedural-v1"
VARIANTS_PER_PROFILE_DEFAULT = 5

PROCEDURAL_SOURCE_META = {
    "source_name": "procedural",
    "source_url": None,
    "license_notes": "Synthetic layout generated in-repo; topology validated for alarm planning.",
}

_INTERIOR_TOP = 2
_INTERIOR_LEFT = 2
_INTERIOR_BOTTOM = 36
_INTERIOR_RIGHT = 37

_WINDOW_ROOM_TYPES = frozenset({"living_comedor", "dormitorio", "cocina", "oficina"})

ROOM_TYPE_COLORS: dict[str, tuple[int, int, int]] = {
    "living_comedor": (210, 232, 246),
    "cocina": (255, 236, 179),
    "dormitorio": (214, 228, 255),
    "bano": (204, 240, 230),
    "lavadero": (230, 220, 250),
    "cochera": (220, 220, 220),
    "oficina": (255, 224, 214),
    "otros": (245, 230, 210),
}

ROOM_TYPE_LABELS: dict[str, str] = {
    "living_comedor": "Living comedor",
    "cocina": "Cocina",
    "dormitorio": "Dormitorio",
    "bano": "Baño",
    "lavadero": "Lavadero",
    "cochera": "Cochera",
    "oficina": "Oficina",
    "otros": "Otros",
    "circulacion": "Circulación",
}


@dataclass(frozen=True)
class RoomSpec:
    kind: str
    room_id: int


def normalize_counts(raw_counts: dict[str, Any]) -> dict[str, int]:
    return {key: max(0, int(raw_counts.get(key, 0) or 0)) for key in ENVIRONMENT_COUNT_KEYS}


def enumerate_supported_profiles() -> list[dict[str, int]]:
    profiles: list[dict[str, int]] = []
    for (
        dormitorios,
        banos,
        cocina,
        lavadero,
        cochera,
        oficina_escritorio,
        otros,
    ) in product(range(5), range(1, 4), range(2), range(2), range(2), range(2), range(3)):
        profiles.append(
            {
                "dormitorios": dormitorios,
                "banos": banos,
                "cocina": cocina,
                "living_comedor": 1,
                "lavadero": lavadero,
                "cochera": cochera,
                "oficina_escritorio": oficina_escritorio,
                "otros": otros,
            }
        )
    return profiles


def profile_base_slug(counts: dict[str, int]) -> str:
    normalized = normalize_counts(counts)
    parts = ["proc"]
    dormitorios = normalized["dormitorios"]
    parts.append("studio" if dormitorios == 0 else f"{dormitorios}bed")
    parts.append(f"{normalized['banos']}bath")
    if not normalized["cocina"]:
        parts.append("nok")
    if normalized["lavadero"]:
        parts.append("lav")
    if normalized["cochera"]:
        parts.append("coch")
    if normalized["oficina_escritorio"]:
        parts.append("ofic")
    otros = normalized["otros"]
    if otros == 1:
        parts.append("o1")
    elif otros == 2:
        parts.append("o2")
    return "-".join(parts)


def template_id_for_profile(counts: dict[str, int], variant_index: int) -> str:
    return f"{profile_base_slug(counts)}-{variant_index:03d}"


def profile_label(counts: dict[str, int]) -> str:
    normalized = normalize_counts(counts)
    parts: list[str] = []
    if normalized["dormitorios"] == 0:
        parts.append("monoambiente")
    else:
        parts.append(
            f"{normalized['dormitorios']} dormitorio{'s' if normalized['dormitorios'] != 1 else ''}"
        )
    parts.append(f"{normalized['banos']} bano{'s' if normalized['banos'] != 1 else ''}")
    if normalized["cocina"]:
        parts.append("cocina")
    parts.append("living comedor")
    if normalized["lavadero"]:
        parts.append("lavadero")
    if normalized["cochera"]:
        parts.append("cochera")
    if normalized["oficina_escritorio"]:
        parts.append("oficina")
    if normalized["otros"]:
        parts.append(f"otros x{normalized['otros']}")
    return ", ".join(parts)


def profile_seed(profile_index: int, variant_index: int) -> int:
    return profile_index * 10_000 + variant_index * 1_000


def room_specs_from_counts(counts: dict[str, int]) -> list[RoomSpec]:
    specs: list[RoomSpec] = []
    room_id = 1
    if counts["living_comedor"]:
        specs.append(RoomSpec("living_comedor", room_id))
        room_id += 1
    if counts["cocina"]:
        specs.append(RoomSpec("cocina", room_id))
        room_id += 1
    for _ in range(counts["dormitorios"]):
        specs.append(RoomSpec("dormitorio", room_id))
        room_id += 1
    for _ in range(counts["banos"]):
        specs.append(RoomSpec("bano", room_id))
        room_id += 1
    for _ in range(counts["lavadero"]):
        specs.append(RoomSpec("lavadero", room_id))
        room_id += 1
    for _ in range(counts["cochera"]):
        specs.append(RoomSpec("cochera", room_id))
        room_id += 1
    for _ in range(counts["oficina_escritorio"]):
        specs.append(RoomSpec("oficina", room_id))
        room_id += 1
    for _ in range(counts["otros"]):
        specs.append(RoomSpec("otros", room_id))
        room_id += 1
    return specs


def build_rooms_metadata(specs: list[RoomSpec]) -> dict[str, dict[str, str]]:
    counters: defaultdict[str, int] = defaultdict(int)
    metadata: dict[str, dict[str, str]] = {}
    for spec in specs:
        counters[spec.kind] += 1
        label = ROOM_TYPE_LABELS[spec.kind]
        if spec.kind in {"dormitorio", "bano", "otros"} and counters[spec.kind] > 1:
            label = f"{label} {counters[spec.kind]}"
        room_type = "oficina_escritorio" if spec.kind == "oficina" else spec.kind
        metadata[str(spec.room_id)] = {"room_type": room_type, "label": label}
    return metadata


def _init_building_shell(entry_col: int) -> np.ndarray:
    struct = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.uint8)
    struct[1, _INTERIOR_LEFT : _INTERIOR_RIGHT + 1] = _WALL
    struct[1, entry_col] = _DOOR
    struct[_INTERIOR_BOTTOM, _INTERIOR_LEFT : _INTERIOR_RIGHT + 1] = _WALL
    struct[_INTERIOR_TOP : _INTERIOR_BOTTOM + 1, 1] = _WALL
    struct[_INTERIOR_TOP : _INTERIOR_BOTTOM + 1, _INTERIOR_RIGHT] = _WALL
    struct[1, 1] = _WALL
    struct[1, _INTERIOR_RIGHT] = _WALL
    struct[_INTERIOR_BOTTOM, 1] = _WALL
    struct[_INTERIOR_BOTTOM, _INTERIOR_RIGHT] = _WALL
    return struct


def _carve_room(
    struct: np.ndarray,
    rooms: np.ndarray,
    *,
    r0: int,
    c0: int,
    height: int,
    width: int,
    room_id: int,
    door_side: str = "south",
) -> None:
    r1 = r0 + height - 1
    c1 = c0 + width - 1
    if r0 < _INTERIOR_TOP or c0 < _INTERIOR_LEFT or r1 > _INTERIOR_BOTTOM or c1 > _INTERIOR_RIGHT:
        raise ValueError(f"Room box out of interior bounds: ({r0},{c0},{height},{width})")
    struct[r0 : r0 + height, c0 : c0 + width] = _INTERIOR
    rooms[r0 : r0 + height, c0 : c0 + width] = room_id
    struct[r0, c0 : c0 + width] = _WALL
    struct[r1, c0 : c0 + width] = _WALL
    struct[r0 : r0 + height, c0] = _WALL
    struct[r0 : r0 + height, c1] = _WALL

    door_offset = max(1, width // 2)
    row_offset = max(1, height // 2)
    if door_side == "south":
        struct[r1, c0 + door_offset] = _DOOR
    elif door_side == "north":
        struct[r0, c0 + door_offset] = _DOOR
    elif door_side == "east":
        struct[r0 + row_offset, c1] = _DOOR
    else:
        struct[r0 + row_offset, c0] = _DOOR


def _partition_lengths(total: int, parts: int, seed: int) -> list[int]:
    if parts <= 0:
        return []
    if parts == 1:
        return [total]
    base = total // parts
    remainder = total % parts
    lengths = [base + (1 if index < remainder else 0) for index in range(parts)]
    shift = seed % parts
    return lengths[shift:] + lengths[:shift]


def _layout_boxes(room_count: int, seed: int) -> list[tuple[int, int, int, int]]:
    inner_h = _INTERIOR_BOTTOM - _INTERIOR_TOP + 1
    inner_w = _INTERIOR_RIGHT - _INTERIOR_LEFT + 1
    if room_count <= 1:
        return [(_INTERIOR_TOP, _INTERIOR_LEFT, inner_h, inner_w)]

    variants = [
        lambda: _grid_boxes(room_count, seed, rows=2, cols=max(1, (room_count + 1) // 2)),
        lambda: _grid_boxes(room_count, seed + 1, rows=max(1, (room_count + 1) // 2), cols=2),
        lambda: _strip_boxes(room_count, seed + 2, horizontal=True),
        lambda: _strip_boxes(room_count, seed + 3, horizontal=False),
        lambda: _l_shape_boxes(room_count, seed + 4),
    ]
    for variant in variants:
        try:
            boxes = variant()
            if len(boxes) >= room_count:
                return boxes[:room_count]
        except ValueError:
            continue
    return _grid_boxes(room_count, seed, rows=2, cols=max(2, (room_count + 1) // 2))[:room_count]


def _grid_boxes(room_count: int, seed: int, *, rows: int, cols: int) -> list[tuple[int, int, int, int]]:
    while rows * cols < room_count:
        cols += 1
    row_heights = _partition_lengths(_INTERIOR_BOTTOM - _INTERIOR_TOP + 1, rows, seed)
    col_widths = _partition_lengths(_INTERIOR_RIGHT - _INTERIOR_LEFT + 1, cols, seed + 7)
    boxes: list[tuple[int, int, int, int]] = []
    row_start = _INTERIOR_TOP
    for row_height in row_heights:
        col_start = _INTERIOR_LEFT
        for col_width in col_widths:
            if len(boxes) >= room_count:
                return boxes
            boxes.append((row_start, col_start, row_height, col_width))
            col_start += col_width
        row_start += row_height
    return boxes


def _strip_boxes(room_count: int, seed: int, *, horizontal: bool) -> list[tuple[int, int, int, int]]:
    inner_h = _INTERIOR_BOTTOM - _INTERIOR_TOP + 1
    inner_w = _INTERIOR_RIGHT - _INTERIOR_LEFT + 1
    if horizontal:
        lengths = _partition_lengths(inner_w, room_count, seed)
        boxes = []
        col = _INTERIOR_LEFT
        for length in lengths:
            boxes.append((_INTERIOR_TOP, col, inner_h, length))
            col += length
        return boxes
    lengths = _partition_lengths(inner_h, room_count, seed)
    boxes = []
    row = _INTERIOR_TOP
    for length in lengths:
        boxes.append((row, _INTERIOR_LEFT, length, inner_w))
        row += length
    return boxes


def _l_shape_boxes(room_count: int, seed: int) -> list[tuple[int, int, int, int]]:
    inner_h = _INTERIOR_BOTTOM - _INTERIOR_TOP + 1
    inner_w = _INTERIOR_RIGHT - _INTERIOR_LEFT + 1
    split = max(2, min(inner_h - 2, 8 + (seed % 6)))
    top_h = split
    bottom_h = inner_h - split
    left_w = max(2, min(inner_w - 2, inner_w // 2 + (seed % 3) - 1))
    right_w = inner_w - left_w
    boxes = [
        (_INTERIOR_TOP, _INTERIOR_LEFT, top_h, inner_w),
        (_INTERIOR_TOP + top_h, _INTERIOR_LEFT, bottom_h, left_w),
    ]
    remaining = room_count - 2
    if remaining <= 0:
        return boxes[:room_count]
    sub_widths = _partition_lengths(right_w, remaining, seed + 5)
    adjusted = []
    col = _INTERIOR_LEFT + left_w
    for width in sub_widths:
        adjusted.append((_INTERIOR_TOP + top_h, col, bottom_h, width))
        col += width
    return (boxes + adjusted)[:room_count]


def _touches_exterior(struct: np.ndarray, row: int, col: int) -> bool:
    rows, cols = struct.shape
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = row + dr, col + dc
        if 0 <= nr < rows and 0 <= nc < cols and int(struct[nr, nc]) == _EXTERIOR:
            return True
    return False


def _adjacent_room_ids(struct: np.ndarray, rooms: np.ndarray, row: int, col: int) -> list[int]:
    rows, cols = struct.shape
    found: list[int] = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = row + dr, col + dc
        if 0 <= nr < rows and 0 <= nc < cols and int(struct[nr, nc]) == _INTERIOR:
            room_id = int(rooms[nr, nc])
            if room_id > 0:
                found.append(room_id)
    return found


def _add_windows(struct: np.ndarray, rooms: np.ndarray, specs: list[RoomSpec]) -> list[str]:
    room_kind = {spec.room_id: spec.kind for spec in specs}
    placed_rooms: set[int] = set()
    exceptions: list[str] = []

    rows, cols = struct.shape
    for row in range(rows):
        for col in range(cols):
            if int(struct[row, col]) != _WALL or not _touches_exterior(struct, row, col):
                continue
            for room_id in _adjacent_room_ids(struct, rooms, row, col):
                kind = room_kind.get(room_id)
                if kind not in _WINDOW_ROOM_TYPES or room_id in placed_rooms:
                    continue
                struct[row, col] = _WINDOW
                placed_rooms.add(room_id)
                break

    for spec in specs:
        if spec.kind in _WINDOW_ROOM_TYPES and spec.room_id not in placed_rooms:
            exceptions.append(spec.kind)
    return exceptions


def generate_layout(
    environment_counts: dict[str, int],
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[RoomSpec], list[str]]:
    counts = normalize_counts(environment_counts)
    specs = room_specs_from_counts(counts)
    if not specs:
        raise ValueError("At least one room is required to generate a layout")

    entry_col = _INTERIOR_LEFT + 4 + (seed % max(1, _INTERIOR_RIGHT - _INTERIOR_LEFT - 8))
    struct = _init_building_shell(entry_col)
    rooms = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.int32)
    inferred = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.int32)

    boxes = _layout_boxes(len(specs), seed)
    door_sides = ("south", "east", "north", "west")
    for index, (spec, (r0, c0, height, width)) in enumerate(zip(specs, boxes, strict=False)):
        _carve_room(
            struct,
            rooms,
            r0=r0,
            c0=c0,
            height=height,
            width=width,
            room_id=spec.room_id,
            door_side=door_sides[(seed + index) % len(door_sides)],
        )

    _fill_enclosed_exterior(struct)
    window_exceptions = _add_windows(struct, rooms, specs)
    return struct, rooms, inferred, specs, window_exceptions


def _fill_enclosed_exterior(struct: np.ndarray) -> None:
    for row in range(_INTERIOR_TOP, _INTERIOR_BOTTOM + 1):
        for col in range(_INTERIOR_LEFT, _INTERIOR_RIGHT + 1):
            if int(struct[row, col]) == _EXTERIOR:
                struct[row, col] = _INTERIOR


def generate_validated_layout(
    environment_counts: dict[str, int],
    seed: int,
    *,
    max_seed_span: int = 128,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int, list[RoomSpec], list[str]] | None:
    for offset in range(max_seed_span):
        candidate_seed = seed + offset
        try:
            struct, rooms, inferred, specs, window_exceptions = generate_layout(environment_counts, candidate_seed)
        except ValueError:
            continue
        if not review_blocking_errors(struct):
            return struct, rooms, inferred, candidate_seed, specs, window_exceptions
    return None


def generate_distinct_layouts(
    environment_counts: dict[str, int],
    *,
    count: int,
    start_seed: int = 0,
) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, int, list[RoomSpec], list[str]]]:
    counts = normalize_counts(environment_counts)
    layouts: list[tuple[np.ndarray, np.ndarray, np.ndarray, int, list[RoomSpec], list[str]]] = []
    seen: set[str] = set()
    seed = start_seed
    attempts = 0
    max_attempts = max(count * 64, 256)

    while len(layouts) < count and attempts < max_attempts:
        attempts += 1
        try:
            struct, rooms, inferred, specs, window_exceptions = generate_layout(counts, seed)
        except ValueError:
            seed += 1
            continue
        seed += 1
        if review_blocking_errors(struct):
            continue
        checksum = matrix_checksum(struct, rooms, inferred)
        if checksum in seen:
            continue
        seen.add(checksum)
        layouts.append((struct, rooms, inferred, seed - 1, specs, window_exceptions))
    return layouts


def template_payload(
    *,
    template_id: str,
    label: str,
    environment_counts: dict[str, int],
    struct: np.ndarray,
    rooms: np.ndarray,
    rooms_inferred: np.ndarray,
    seed: int,
    variant_index: int,
    generator_version: str = GENERATOR_VERSION_DEFAULT,
    rooms_metadata: dict[str, dict[str, str]] | None = None,
    window_exceptions: list[str] | None = None,
) -> dict[str, Any]:
    counts = normalize_counts(environment_counts)
    specs = room_specs_from_counts(counts)
    metadata = rooms_metadata or build_rooms_metadata(specs)
    checksum = matrix_checksum(struct, rooms, rooms_inferred)
    payload: dict[str, Any] = {
        "template_id": template_id,
        "version": 1,
        "label": label,
        "environment_counts": counts,
        "variant_index": variant_index,
        "generator_version": generator_version,
        "generation_seed": seed,
        "matrix_checksum": checksum,
        "validation_status": "valid",
        "cell_size_m": CELL_SIZE_M,
        "grid_shape": list(GRID_SHAPE),
        "struct": struct.astype(int).tolist(),
        "rooms": rooms.astype(int).tolist(),
        "rooms_inferred": rooms_inferred.astype(int).tolist(),
        "rooms_metadata": metadata,
        "preview_image": f"{template_id}.png",
        **PROCEDURAL_SOURCE_META,
        "preview_source": "procedural_render",
    }
    if window_exceptions:
        payload["window_exceptions"] = window_exceptions
    return payload


def write_preview(
    struct: np.ndarray,
    rooms: np.ndarray,
    output_path: Path,
    *,
    rooms_metadata: dict[str, dict[str, str]] | None = None,
    scale: int = 12,
) -> None:
    import cv2

    struct_arr = np.asarray(struct, dtype=np.uint8)
    rooms_arr = np.asarray(rooms, dtype=np.int32)
    rgb = np.full((*struct_arr.shape, 3), 255, dtype=np.uint8)

    room_colors: dict[int, tuple[int, int, int]] = {}
    if rooms_metadata:
        for room_id_str, meta in rooms_metadata.items():
            room_type = str(meta.get("room_type", ""))
            kind = "oficina" if room_type == "oficina_escritorio" else room_type
            room_colors[int(room_id_str)] = ROOM_TYPE_COLORS.get(kind, (248, 248, 248))

    for row in range(struct_arr.shape[0]):
        for col in range(struct_arr.shape[1]):
            value = int(struct_arr[row, col])
            room_id = int(rooms_arr[row, col])
            if value == _INTERIOR and room_id > 0:
                rgb[row, col] = room_colors.get(room_id, (248, 248, 248))
            elif value == _WALL:
                rgb[row, col] = (32, 32, 32)
            elif value == _WINDOW:
                rgb[row, col] = (120, 170, 220)
            elif value == _DOOR:
                rgb[row, col] = (245, 245, 245)

    occupied = struct_arr != _EXTERIOR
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
    scaled = cv2.resize(
        bgr,
        (max(1, bgr.shape[1] * scale), max(1, bgr.shape[0] * scale)),
        interpolation=cv2.INTER_NEAREST,
    )
    cv2.imwrite(str(output_path), scaled)
