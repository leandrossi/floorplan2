from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Any

from app.db.models.project_floor import ProjectFloor

HUB_DEVICE_TYPES = frozenset({"panel", "keyboard", "siren_indoor", "siren_outdoor"})
SENSOR_DEVICE_TYPES = frozenset({"pir", "pircam", "magnetic"})


class MultifloorProposalError(Exception):
    pass


def _device_type(device: dict[str, Any]) -> str:
    return str(device.get("device_type") or device.get("type") or "").strip().lower()


def _interior_cells(struct: list[list[int]]) -> list[list[int]]:
    cells: list[list[int]] = []
    for row_index, row in enumerate(struct):
        if not isinstance(row, list):
            continue
        for col_index, value in enumerate(row):
            try:
                if int(value) == 4:
                    cells.append([row_index, col_index])
            except (TypeError, ValueError):
                continue
    return cells


def _door_cells(struct: list[list[int]]) -> list[list[int]]:
    cells: list[list[int]] = []
    for row_index, row in enumerate(struct):
        if not isinstance(row, list):
            continue
        for col_index, value in enumerate(row):
            try:
                if int(value) == 3:
                    cells.append([row_index, col_index])
            except (TypeError, ValueError):
                continue
    return cells


def _synthesize_hub_cell(device_type: str, struct: list[list[int]]) -> list[int] | None:
    interiors = _interior_cells(struct)
    if not interiors:
        return None
    if device_type == "panel":
        center = [len(struct) / 2, len(struct[0]) / 2 if struct and isinstance(struct[0], list) else 0]
        return min(interiors, key=lambda cell: abs(cell[0] - center[0]) + abs(cell[1] - center[1]))
    if device_type in {"siren_indoor", "siren_outdoor"}:
        doors = _door_cells(struct)
        if doors:
            return doors[0]
    return interiors[0]


def aggregate_floor_devices(
    floor_outputs: list[dict[str, Any]],
    *,
    main_floor: ProjectFloor,
    main_struct: list[list[int]],
) -> tuple[list[dict[str, Any]], dict[str, int], dict[str, Any]]:
    merged_devices: list[dict[str, Any]] = []
    counts: dict[str, int] = defaultdict(int)
    hub_candidates: dict[str, list[dict[str, Any]]] = defaultdict(list)
    dropped_duplicates: list[dict[str, str]] = []

    for output in floor_outputs:
        floor_id = str(output["floor_id"])
        floor_index = int(output["floor_index"])
        for device in output.get("devices", []):
            if not isinstance(device, dict):
                continue
            dtype = _device_type(device)
            tagged = {
                **device,
                "floor_id": floor_id,
                "floor_index": floor_index,
            }
            if dtype in HUB_DEVICE_TYPES:
                hub_candidates[dtype].append(tagged)
            else:
                merged_devices.append(tagged)
                counts[dtype] += 1

    main_floor_id = str(main_floor.id)
    hub_policy: dict[str, Any] = {
        "main_floor_id": main_floor_id,
        "capped_device_types": sorted(HUB_DEVICE_TYPES),
        "dropped_duplicates": dropped_duplicates,
        "synthesized": [],
    }

    for dtype in sorted(HUB_DEVICE_TYPES):
        candidates = hub_candidates.get(dtype, [])
        selected = next((item for item in candidates if item.get("floor_id") == main_floor_id), None)
        if selected is None and candidates:
            selected = candidates[0]
            if selected.get("floor_id") != main_floor_id:
                dropped_duplicates.append(
                    {
                        "device_type": dtype,
                        "floor_id": str(selected.get("floor_id")),
                        "reason": "moved_to_main_floor",
                    }
                )
                selected = {**selected, "floor_id": main_floor_id, "floor_index": main_floor.floor_index}
        if selected is None:
            cell = _synthesize_hub_cell(dtype, main_struct)
            if cell is None:
                raise MultifloorProposalError(f"Missing hub placement for {dtype} on main floor.")
            selected = {
                "device_type": dtype,
                "type": dtype,
                "cell": cell,
                "floor_id": main_floor_id,
                "floor_index": main_floor.floor_index,
                "label": dtype.replace("_", " ").title(),
            }
            hub_policy["synthesized"].append({"device_type": dtype, "cell": cell})
        elif selected.get("floor_id") != main_floor_id:
            selected = {**selected, "floor_id": main_floor_id, "floor_index": main_floor.floor_index}

        for duplicate in candidates:
            if duplicate is not selected and duplicate.get("floor_id") != main_floor_id:
                dropped_duplicates.append(
                    {
                        "device_type": dtype,
                        "floor_id": str(duplicate.get("floor_id")),
                        "reason": "global_cap",
                    }
                )

        merged_devices.append(selected)
        counts[dtype] = 1

    hub_policy["dropped_duplicates"] = dropped_duplicates
    return merged_devices, dict(counts), {"hub_policy": hub_policy}
