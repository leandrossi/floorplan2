"""Visual and topological quality scoring for floorplan layout candidates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

_EXTERIOR = 0
_WALL = 1
_WINDOW = 2
_DOOR = 3
_INTERIOR = 4

_WINDOW_ROOM_TYPES = frozenset({"living_comedor", "dormitorio", "cocina", "oficina", "oficina_escritorio"})


@dataclass(frozen=True)
class VisualAcceptanceChecklist:
    """Human-reviewable criteria for residential-credible layouts."""

    min_distinct_room_aspect_ratios: int = 2
    min_interior_doors: int = 2
    min_windows: int = 1
    requires_exterior_main_door: bool = True
    min_shared_wall_doors: int = 1
    max_uniform_room_area_ratio: float = 0.85


@dataclass
class VisualQualityScore:
    passed: bool
    score: float
    checks: dict[str, bool]
    metrics: dict[str, Any]
    failures: list[str]


def _touches_exterior(struct: np.ndarray, row: int, col: int) -> bool:
    rows, cols = struct.shape
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = row + dr, col + dc
        if 0 <= nr < rows and 0 <= nc < cols and int(struct[nr, nc]) == _EXTERIOR:
            return True
    return False


def _door_touches_exterior(struct: np.ndarray, row: int, col: int) -> bool:
    rows, cols = struct.shape
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = row + dr, col + dc
        if 0 <= nr < rows and 0 <= nc < cols and int(struct[nr, nc]) == _EXTERIOR:
            return True
    return False


def _room_areas(rooms: np.ndarray, specs_room_ids: set[int]) -> dict[int, int]:
    areas: dict[int, int] = {}
    for room_id in specs_room_ids:
        areas[room_id] = int(np.sum(rooms == room_id))
    return areas


def _aspect_ratios(rooms: np.ndarray, room_ids: set[int]) -> list[float]:
    ratios: list[float] = []
    for room_id in room_ids:
        mask = rooms == room_id
        if not np.any(mask):
            continue
        rows = np.where(np.any(mask, axis=1))[0]
        cols = np.where(np.any(mask, axis=0))[0]
        height = max(1, int(rows[-1] - rows[0] + 1))
        width = max(1, int(cols[-1] - cols[0] + 1))
        ratios.append(max(height, width) / min(height, width))
    return ratios


def _shared_wall_doors(struct: np.ndarray, rooms: np.ndarray) -> int:
    rows, cols = struct.shape
    count = 0
    for row in range(rows):
        for col in range(cols):
            if int(struct[row, col]) != _DOOR:
                continue
            adjacent_rooms: set[int] = set()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = row + dr, col + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    if int(struct[nr, nc]) == _INTERIOR:
                        rid = int(rooms[nr, nc])
                        if rid > 0:
                            adjacent_rooms.add(rid)
            if len(adjacent_rooms) >= 2:
                count += 1
            elif len(adjacent_rooms) == 1 and not _door_touches_exterior(struct, row, col):
                count += 1
    return count


def _windows_for_main_rooms(
    struct: np.ndarray,
    rooms: np.ndarray,
    rooms_metadata: dict[str, dict[str, str]],
) -> int:
    room_kind = {int(k): v.get("room_type", "") for k, v in rooms_metadata.items()}
    rows, cols = struct.shape
    count = 0
    for row in range(rows):
        for col in range(cols):
            if int(struct[row, col]) != _WINDOW:
                continue
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = row + dr, col + dc
                if 0 <= nr < rows and 0 <= nc < cols and int(struct[nr, nc]) == _INTERIOR:
                    kind = room_kind.get(int(rooms[nr, nc]), "")
                    if kind in _WINDOW_ROOM_TYPES:
                        count += 1
                        break
    return count


def checklist_for_room_count(room_count: int) -> VisualAcceptanceChecklist:
    """Scale door expectations for small units (studio) vs full apartments."""
    min_doors = 1 if room_count <= 2 else 2
    return VisualAcceptanceChecklist(min_interior_doors=min_doors)


def score_visual_quality(
    struct: list[list[int]] | np.ndarray,
    rooms: list[list[int]] | np.ndarray,
    rooms_metadata: dict[str, dict[str, str]],
    *,
    checklist: VisualAcceptanceChecklist | None = None,
) -> VisualQualityScore:
    if checklist is None:
        checklist = checklist_for_room_count(len(rooms_metadata))
    struct_arr = np.asarray(struct, dtype=np.uint8)
    rooms_arr = np.asarray(rooms, dtype=np.int32)
    room_ids = {int(k) for k in rooms_metadata}

    door_count = int(np.sum(struct_arr == _DOOR))
    window_count = int(np.sum(struct_arr == _WINDOW))
    main_entry = any(
        int(struct_arr[row, col]) == _DOOR and _door_touches_exterior(struct_arr, row, col)
        for row in range(struct_arr.shape[0])
        for col in range(struct_arr.shape[1])
    )
    shared_doors = _shared_wall_doors(struct_arr, rooms_arr)
    aspects = _aspect_ratios(rooms_arr, room_ids)
    distinct_aspects = len({round(r, 1) for r in aspects})
    areas = list(_room_areas(rooms_arr, room_ids).values())
    uniform_ratio = 1.0
    if len(areas) >= 2:
        uniform_ratio = min(areas) / max(areas)
    main_room_windows = _windows_for_main_rooms(struct_arr, rooms_arr, rooms_metadata)

    checks = {
        "distinct_aspect_ratios": distinct_aspects >= checklist.min_distinct_room_aspect_ratios,
        "interior_doors": door_count >= checklist.min_interior_doors,
        "windows_present": window_count >= checklist.min_windows,
        "main_entry_exterior": (not checklist.requires_exterior_main_door) or main_entry,
        "shared_wall_doors": shared_doors >= checklist.min_shared_wall_doors,
        "room_size_variation": uniform_ratio < checklist.max_uniform_room_area_ratio,
        "main_room_windows": main_room_windows >= 1,
    }
    failures = [name for name, ok in checks.items() if not ok]
    passed = not failures
    score = sum(1 for ok in checks.values() if ok) / len(checks)

    return VisualQualityScore(
        passed=passed,
        score=score,
        checks=checks,
        metrics={
            "door_count": door_count,
            "window_count": window_count,
            "shared_wall_doors": shared_doors,
            "distinct_aspect_ratios": distinct_aspects,
            "room_area_uniformity": round(uniform_ratio, 3),
            "main_room_windows": main_room_windows,
        },
        failures=failures,
    )
