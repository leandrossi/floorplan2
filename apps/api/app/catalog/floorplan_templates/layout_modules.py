"""Module-based layout assembler: pre-authored residential typologies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .generate_procedural_templates import RoomSpec, build_rooms_metadata, normalize_counts
from .layout_graph_first import (
    GRID_COLS,
    GRID_ROWS,
    _BOTTOM,
    _DOOR,
    _EXTERIOR,
    _INTERIOR,
    _LEFT,
    _RIGHT,
    _TOP,
    _WALL,
    _WINDOW,
    _add_exterior_windows,
    _carve_room,
    _init_shell,
    _place_door_on_shared_wall,
    PlacedRoom,
)
from .template_validation import matrix_checksum, review_blocking_errors

_MODULE_LIBRARY: dict[str, list[dict[str, Any]]] = {
    "studio": [
        {
            "module_id": "studio-open",
            "rooms": [
                {"kind": "living_comedor", "r0": 4, "c0": 4, "h": 18, "w": 22},
                {"kind": "bano", "r0": 4, "c0": 26, "h": 8, "w": 7},
            ],
            "doors": [(0, 1)],
        },
    ],
    "1bed-basic": [
        {
            "module_id": "1bed-linear",
            "rooms": [
                {"kind": "living_comedor", "r0": 4, "c0": 4, "h": 14, "w": 14},
                {"kind": "cocina", "r0": 4, "c0": 20, "h": 8, "w": 9},
                {"kind": "dormitorio", "r0": 4, "c0": 30, "h": 12, "w": 6},
                {"kind": "bano", "r0": 18, "c0": 20, "h": 7, "w": 6},
            ],
            "doors": [(0, 1), (0, 2), (0, 3)],
        },
    ],
    "2bed-basic": [
        {
            "module_id": "2bed-corridor",
            "rooms": [
                {"kind": "living_comedor", "r0": 4, "c0": 4, "h": 14, "w": 16},
                {"kind": "cocina", "r0": 20, "c0": 4, "h": 8, "w": 10},
                {"kind": "dormitorio", "r0": 4, "c0": 24, "h": 10, "w": 10},
                {"kind": "dormitorio", "r0": 16, "c0": 24, "h": 10, "w": 10},
                {"kind": "bano", "r0": 28, "c0": 24, "h": 6, "w": 7},
            ],
            "doors": [(0, 1), (0, 2), (2, 4), (3, 4)],
        },
        {
            "module_id": "2bed-l-shape",
            "rooms": [
                {"kind": "living_comedor", "r0": 4, "c0": 4, "h": 12, "w": 18},
                {"kind": "cocina", "r0": 4, "c0": 24, "h": 8, "w": 9},
                {"kind": "dormitorio", "r0": 18, "c0": 4, "h": 10, "w": 11},
                {"kind": "dormitorio", "r0": 18, "c0": 17, "h": 10, "w": 10},
                {"kind": "bano", "r0": 30, "c0": 4, "h": 6, "w": 7},
            ],
            "doors": [(0, 1), (0, 2), (2, 4), (3, 4)],
        },
    ],
}


def _profile_key(counts: dict[str, int]) -> str | None:
    c = normalize_counts(counts)
    if c["dormitorios"] == 0 and c["banos"] == 1 and not c["cocina"]:
        return "studio"
    if c == {
        "dormitorios": 1,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 0,
        "cochera": 0,
        "oficina_escritorio": 0,
        "otros": 0,
    }:
        return "1bed-basic"
    if c == {
        "dormitorios": 2,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 0,
        "cochera": 0,
        "oficina_escritorio": 0,
        "otros": 0,
    }:
        return "2bed-basic"
    return None


def _counts_match_module(counts: dict[str, int], module: dict[str, Any]) -> bool:
    c = normalize_counts(counts)
    kinds: dict[str, int] = {}
    for room in module["rooms"]:
        kinds[room["kind"]] = kinds.get(room["kind"], 0) + 1
    type_map = {
        "dormitorio": "dormitorios",
        "bano": "banos",
        "cocina": "cocina",
        "living_comedor": "living_comedor",
        "lavadero": "lavadero",
        "cochera": "cochera",
        "oficina": "oficina_escritorio",
        "otros": "otros",
    }
    for kind, need in kinds.items():
        env_key = type_map.get(kind, kind)
        if c.get(env_key, 0) != need:
            return False
    return True


def generate_module_layout(
    environment_counts: dict[str, int],
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[RoomSpec], list[str]] | None:
    key = _profile_key(environment_counts)
    if key is None:
        return None
    modules = _MODULE_LIBRARY.get(key, [])
    if not modules:
        return None
    module = modules[seed % len(modules)]
    if not _counts_match_module(environment_counts, module):
        return None

    counts = normalize_counts(environment_counts)
    specs: list[RoomSpec] = []
    room_id = 1
    kind_counters: dict[str, int] = {}
    for room_def in module["rooms"]:
        kind = room_def["kind"]
        kind_counters[kind] = kind_counters.get(kind, 0) + 1
        specs.append(RoomSpec(kind, room_id))
        room_id += 1

    entry_col = _LEFT + 6 + (seed % 8)
    struct = _init_shell(entry_col)
    rooms = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.int32)
    inferred = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.int32)

    placed: list[PlacedRoom] = []
    for spec, room_def in zip(specs, module["rooms"], strict=False):
        placed_room = PlacedRoom(spec, room_def["r0"], room_def["c0"], room_def["h"], room_def["w"])
        _carve_room(struct, rooms, placed_room)
        placed.append(placed_room)

    for pair in module.get("doors", []):
        if isinstance(pair, dict):
            a_idx, b_idx = int(pair["a"]), int(pair["b"])
        elif isinstance(pair, (list, tuple)) and len(pair) == 2:
            a_idx, b_idx = int(pair[0]), int(pair[1])
        else:
            continue
        if 0 <= a_idx < len(placed) and 0 <= b_idx < len(placed):
            from .layout_graph_first import _adjacent_pair

            edge = _adjacent_pair(placed[a_idx], placed[b_idx])
            if edge:
                _place_door_on_shared_wall(struct, placed[a_idx], placed[b_idx], edge, seed)

    _add_exterior_windows(struct, rooms, specs)

    from .layout_graph_first import _fill_enclosed_exterior

    _fill_enclosed_exterior(struct)
    return struct, rooms, inferred, specs, []


def generate_module_variants(
    environment_counts: dict[str, int],
    *,
    count: int,
    start_seed: int = 0,
) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, int, list[RoomSpec], list[str]]]:
    results: list[tuple[np.ndarray, np.ndarray, np.ndarray, int, list[RoomSpec], list[str]]] = []
    seen: set[str] = set()
    seed = start_seed
    attempts = 0
    while len(results) < count and attempts < 64:
        attempts += 1
        layout = generate_module_layout(environment_counts, seed)
        seed += 1
        if layout is None:
            continue
        struct, rooms, inferred, specs, window_exc = layout
        if review_blocking_errors(struct):
            continue
        checksum = matrix_checksum(struct, rooms, inferred)
        if checksum in seen:
            continue
        seen.add(checksum)
        results.append((struct, rooms, inferred, seed - 1, specs, window_exc))
    return results
