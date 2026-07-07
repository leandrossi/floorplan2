"""Graph-first procedural layout: circulation, shared-wall doors, varied footprints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .generate_procedural_templates import (
    RoomSpec,
    build_rooms_metadata,
    normalize_counts,
    room_specs_from_counts,
)
from .template_validation import review_blocking_errors

_EXTERIOR = 0
_WALL = 1
_WINDOW = 2
_DOOR = 3
_INTERIOR = 4

GRID_ROWS, GRID_COLS = 40, 40
_TOP, _LEFT, _BOTTOM, _RIGHT = 2, 2, 36, 37
_INNER_H = _BOTTOM - _TOP + 1
_INNER_W = _RIGHT - _LEFT + 1

CIRCULATION_KIND = "circulacion"

# width x height priors per room type (cells)
FOOTPRINTS: dict[str, tuple[int, int]] = {
    "living_comedor": (16, 14),
    "cocina": (9, 8),
    "dormitorio": (11, 10),
    "bano": (6, 7),
    "lavadero": (5, 6),
    "cochera": (12, 10),
    "oficina": (9, 9),
    "otros": (7, 7),
    CIRCULATION_KIND: (5, 14),
}

_WINDOW_ROOM_TYPES = frozenset({"living_comedor", "dormitorio", "cocina", "oficina"})


@dataclass(frozen=True)
class PlacedRoom:
    spec: RoomSpec
    r0: int
    c0: int
    height: int
    width: int


def _footprint(kind: str, seed: int) -> tuple[int, int]:
    w, h = FOOTPRINTS.get(kind, (8, 8))
    jitter = seed % 3
    if kind == "dormitorio":
        return (w + jitter, h)
    if kind == "bano":
        return (max(5, w - jitter), h)
    if kind == "living_comedor":
        return (w + (seed % 2), h + (seed % 2))
    return (w, h)


def _room_specs_with_circulation(counts: dict[str, int]) -> list[RoomSpec]:
    specs = room_specs_from_counts(counts)
    max_id = max((s.room_id for s in specs), default=0)
    return [RoomSpec(CIRCULATION_KIND, max_id + 1), *specs]


def _place_rooms(specs: list[RoomSpec], seed: int) -> list[PlacedRoom]:
    """Place living + circulation spine, then pack remaining rooms along the spine."""
    by_kind: dict[str, list[RoomSpec]] = {}
    for spec in specs:
        by_kind.setdefault(spec.kind, []).append(spec)

    circulation = by_kind.pop(CIRCULATION_KIND, [None])[0]
    if circulation is None:
        raise ValueError("circulation room required")

    living_list = by_kind.pop("living_comedor", [])
    if not living_list:
        raise ValueError("living_comedor required")
    living = living_list[0]

    mirror = seed % 2 == 1
    variant = (seed // 2) % 3

    lw, lh = _footprint("living_comedor", seed)
    cw, ch = _footprint(CIRCULATION_KIND, seed + 1)
    lh = min(lh, _INNER_H)
    lw = min(lw, _INNER_W - cw - 2)
    ch = min(ch, _INNER_H)

    if variant == 0:
        circ_c0 = _LEFT + lw + 1
        living_pos = (_TOP, _LEFT, lh, lw)
        circ_pos = (_TOP, circ_c0, ch, cw)
        pack_col = circ_c0 + cw + 1
    elif variant == 1:
        circ_c0 = _LEFT + 2
        living_pos = (_TOP, circ_c0 + cw + 1, lh, lw)
        circ_pos = (_TOP, circ_c0, ch, cw)
        pack_col = _LEFT
    else:
        circ_r0 = _TOP + 2
        lw, lh = min(lw, _INNER_W - 4), min(lh, _INNER_H - cw - 4)
        living_pos = (_TOP, _LEFT, lh, lw)
        circ_pos = (_TOP + lh + 1, _LEFT + 2, cw, lw - 2)
        pack_col = _LEFT + lw + 1

    placed: list[PlacedRoom] = [
        PlacedRoom(living, *living_pos),
        PlacedRoom(circulation, *circ_pos),
    ]

    stack: list[RoomSpec] = []
    for kind in ("cocina", "dormitorio", "bano", "lavadero", "cochera", "oficina", "otros"):
        stack.extend(by_kind.pop(kind, []))

    row = _TOP
    col = pack_col if not mirror else _RIGHT - 10
    for index, spec in enumerate(stack):
        w, h = _footprint(spec.kind, seed + index + 3)
        if row + h > _BOTTOM:
            row = _TOP
            col += w + 1
        if col + w > _RIGHT:
            w = max(5, _RIGHT - col)
        placed.append(PlacedRoom(spec, row, col, h, w))
        row += h + 1

    if mirror:
        for idx, room in enumerate(placed):
            placed[idx] = PlacedRoom(
                room.spec,
                room.r0,
                _RIGHT - (room.c0 - _LEFT) - room.width + 1,
                room.height,
                room.width,
            )

    return placed


def _carve_room(struct: np.ndarray, rooms: np.ndarray, placed: PlacedRoom) -> None:
    r0, c0, h, w = placed.r0, placed.c0, placed.height, placed.width
    r1, c1 = r0 + h - 1, c0 + w - 1
    struct[r0 : r0 + h, c0 : c0 + w] = _INTERIOR
    rooms[r0 : r0 + h, c0 : c0 + w] = placed.spec.room_id
    struct[r0, c0 : c0 + w] = _WALL
    struct[r1, c0 : c0 + w] = _WALL
    struct[r0 : r0 + h, c0] = _WALL
    struct[r0 : r0 + h, c1] = _WALL


def _init_shell(entry_col: int) -> np.ndarray:
    struct = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.uint8)
    struct[1, _LEFT:_RIGHT + 1] = _WALL
    struct[1, entry_col] = _DOOR
    struct[_BOTTOM, _LEFT:_RIGHT + 1] = _WALL
    struct[_TOP:_BOTTOM + 1, 1] = _WALL
    struct[_TOP:_BOTTOM + 1, _RIGHT] = _WALL
    struct[1, 1] = _WALL
    struct[1, _RIGHT] = _WALL
    struct[_BOTTOM, 1] = _WALL
    struct[_BOTTOM, _RIGHT] = _WALL
    return struct


def _adjacent_pair(placed: PlacedRoom, other: PlacedRoom) -> str | None:
    """Return shared edge orientation if rooms touch."""
    a_r1, a_c1 = placed.r0 + placed.height - 1, placed.c0 + placed.width - 1
    b_r1, b_c1 = other.r0 + other.height - 1, other.c0 + other.width - 1
    b_c0 = other.c0
    b_r0 = other.r0
    a_c0 = placed.c0
    a_r0 = placed.r0
    if placed.c0 == b_c1 + 1 or b_c0 == a_c1 + 1:
        if placed.r0 <= b_r1 and b_r0 <= a_r1:
            return "vertical"
    if placed.r0 == b_r1 + 1 or b_r0 == a_r1 + 1:
        if placed.c0 <= b_c1 and b_c0 <= a_c1:
            return "horizontal"
    return None


def _place_door_on_shared_wall(
    struct: np.ndarray,
    a: PlacedRoom,
    b: PlacedRoom,
    orientation: str,
    offset: int,
) -> bool:
    if orientation == "vertical":
        wall_col = a.c0 if a.c0 > b.c0 else b.c0
        start = max(a.r0, b.r0)
        end = min(a.r0 + a.height - 1, b.r0 + b.height - 1)
        if end <= start:
            return False
        row = start + (offset % max(1, end - start))
        if int(struct[row, wall_col]) == _WALL:
            struct[row, wall_col] = _DOOR
            return True
    else:
        wall_row = a.r0 if a.r0 > b.r0 else b.r0
        start = max(a.c0, b.c0)
        end = min(a.c0 + a.width - 1, b.c0 + b.width - 1)
        if end <= start:
            return False
        col = start + (offset % max(1, end - start))
        if int(struct[wall_row, col]) == _WALL:
            struct[wall_row, col] = _DOOR
            return True
    return False


def _connect_circulation(struct: np.ndarray, placed: list[PlacedRoom], seed: int) -> None:
    circulation = next(p for p in placed if p.spec.kind == CIRCULATION_KIND)
    others = [p for p in placed if p.spec.kind != CIRCULATION_KIND]
    door_offset = 0
    for other in others:
        edge = _adjacent_pair(circulation, other)
        if edge and _place_door_on_shared_wall(struct, circulation, other, edge, seed + door_offset):
            door_offset += 2
            continue
        living = next((p for p in placed if p.spec.kind == "living_comedor"), None)
        if living and other.spec.kind == "cocina":
            edge2 = _adjacent_pair(living, other)
            if edge2:
                _place_door_on_shared_wall(struct, living, other, edge2, seed + door_offset)
                door_offset += 2
                continue
        _place_door_toward_room(struct, circulation, other, seed + door_offset)
        door_offset += 1


def _place_door_toward_room(struct: np.ndarray, source: PlacedRoom, target: PlacedRoom, offset: int) -> None:
    """Fallback door on the wall of source that faces target."""
    sr1, sc1 = source.r0 + source.height - 1, source.c0 + source.width - 1
    tr1, tc1 = target.r0 + target.height - 1, target.c0 + target.width - 1
    if target.c0 > sc1:
        wall_col = sc1
        row = source.r0 + 1 + (offset % max(1, source.height - 2))
        if int(struct[row, wall_col]) == _WALL:
            struct[row, wall_col] = _DOOR
    elif target.c0 < source.c0:
        wall_col = source.c0
        row = source.r0 + 1 + (offset % max(1, source.height - 2))
        if int(struct[row, wall_col]) == _WALL:
            struct[row, wall_col] = _DOOR
    elif target.r0 > sr1:
        wall_row = sr1
        col = source.c0 + 1 + (offset % max(1, source.width - 2))
        if int(struct[wall_row, col]) == _WALL:
            struct[wall_row, col] = _DOOR
    elif target.r0 < source.r0:
        wall_row = source.r0
        col = source.c0 + 1 + (offset % max(1, source.width - 2))
        if int(struct[wall_row, col]) == _WALL:
            struct[wall_row, col] = _DOOR


def _add_exterior_windows(
    struct: np.ndarray,
    rooms: np.ndarray,
    specs: list[RoomSpec],
) -> None:
    kind_by_id = {s.room_id: s.kind for s in specs}
    rows, cols = struct.shape
    placed_rooms: set[int] = set()
    for row in range(rows):
        for col in range(cols):
            if int(struct[row, col]) != _WALL or not _touches_exterior(struct, row, col):
                continue
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = row + dr, col + dc
                if 0 <= nr < rows and 0 <= nc < cols and int(struct[nr, nc]) == _INTERIOR:
                    rid = int(rooms[nr, nc])
                    kind = kind_by_id.get(rid, "")
                    if kind in _WINDOW_ROOM_TYPES and rid not in placed_rooms:
                        struct[row, col] = _WINDOW
                        placed_rooms.add(rid)
                        break


def _fill_enclosed_exterior(struct: np.ndarray) -> None:
    for row in range(_TOP, _BOTTOM + 1):
        for col in range(_LEFT, _RIGHT + 1):
            if int(struct[row, col]) == _EXTERIOR:
                struct[row, col] = _INTERIOR


def _clamp_placed(placed: list[PlacedRoom]) -> list[PlacedRoom]:
    clamped: list[PlacedRoom] = []
    for room in placed:
        r0 = max(_TOP, min(room.r0, _BOTTOM))
        c0 = max(_LEFT, min(room.c0, _RIGHT))
        h = min(room.height, _BOTTOM - r0 + 1)
        w = min(room.width, _RIGHT - c0 + 1)
        if h < 4 or w < 4:
            raise ValueError(f"Room too small after clamp: {room.spec.kind}")
        clamped.append(PlacedRoom(room.spec, r0, c0, h, w))
    return clamped


def _touches_exterior(struct: np.ndarray, row: int, col: int) -> bool:
    rows, cols = struct.shape
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = row + dr, col + dc
        if 0 <= nr < rows and 0 <= nc < cols and int(struct[nr, nc]) == _EXTERIOR:
            return True
    return False


def generate_graph_first_layout(
    environment_counts: dict[str, int],
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[RoomSpec], list[str]]:
    counts = normalize_counts(environment_counts)
    specs = _room_specs_with_circulation(counts)
    entry_col = _LEFT + 5 + (seed % max(1, _INNER_W - 10))
    struct = _init_shell(entry_col)
    rooms = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.int32)
    inferred = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.int32)

    placed = _clamp_placed(_place_rooms(specs, seed))
    for room in placed:
        _carve_room(struct, rooms, room)

    _fill_enclosed_exterior(struct)
    _connect_circulation(struct, placed, seed)
    _add_exterior_windows(struct, rooms, specs)

    return struct, rooms, inferred, specs, []


def generate_graph_first_variants(
    environment_counts: dict[str, int],
    *,
    count: int,
    start_seed: int = 0,
) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, int, list[RoomSpec], list[str]]]:
    from .template_validation import matrix_checksum

    results: list[tuple[np.ndarray, np.ndarray, np.ndarray, int, list[RoomSpec], list[str]]] = []
    seen: set[str] = set()
    seed = start_seed
    attempts = 0
    max_attempts = max(count * 64, 256)

    while len(results) < count and attempts < max_attempts:
        attempts += 1
        try:
            struct, rooms, inferred, specs, window_exc = generate_graph_first_layout(environment_counts, seed)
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
        results.append((struct, rooms, inferred, seed - 1, specs, window_exc))
    return results


def build_rooms_metadata_with_circulation(specs: list[RoomSpec]) -> dict[str, dict[str, str]]:
    return build_rooms_metadata(specs)
