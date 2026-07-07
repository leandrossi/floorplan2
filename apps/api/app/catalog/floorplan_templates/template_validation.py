"""Shared topology validation helpers for offline template generation."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np

_REPO_ROOT = Path(__file__).resolve().parents[5]


def ensure_src_path() -> None:
    for relative in ("src", "packages/planner"):
        path = str(_REPO_ROOT / relative)
        if path not in sys.path:
            sys.path.insert(0, path)


def suggest_review_markers(struct: np.ndarray) -> tuple[list[int] | None, list[int] | None]:
    rows, cols = struct.shape

    def value_at(row: int, col: int) -> int | None:
        if 0 <= row < rows and 0 <= col < cols:
            return int(struct[row, col])
        return None

    def touches_exterior(row: int, col: int) -> bool:
        return any(value_at(row + dr, col + dc) == 0 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)))

    door_candidates: list[list[int]] = []
    interior_candidates: list[list[int]] = []
    for row in range(rows):
        for col in range(cols):
            value = int(struct[row, col])
            if value == 3:
                door_candidates.append([row, col])
            elif value == 4:
                interior_candidates.append([row, col])

    main_entry = next(
        (candidate for candidate in door_candidates if touches_exterior(candidate[0], candidate[1])),
        door_candidates[0] if door_candidates else None,
    )
    center_row = rows / 2
    center_col = cols / 2
    electric_board = min(
        interior_candidates,
        key=lambda cell: abs(cell[0] - center_row) + abs(cell[1] - center_col),
        default=None,
    )
    return main_entry, electric_board


def review_blocking_errors(struct: list[list[int]] | np.ndarray) -> list[str]:
    ensure_src_path()
    from grid_topology_validate import validate_grid_for_alarm

    struct_arr = np.asarray(struct, dtype=np.uint8)
    main_entry, electric_board = suggest_review_markers(struct_arr)
    approved = {
        "main_entry": main_entry,
        "electric_board": electric_board,
        "struct_patch": [],
    }
    blocking_errors, _warnings = validate_grid_for_alarm(
        struct_arr,
        approved,
        require_markers=True,
        main_entry_must_touch_exterior=True,
    )
    return list(blocking_errors)


def normalize_error_code(message: str) -> str:
    match = re.match(r"^([A-Z0-9_]+)", message.strip())
    return match.group(1) if match else "UNKNOWN"


def materialized_review_blocking_errors(
    struct: list[list[int]] | np.ndarray,
    rooms: list[list[int]] | np.ndarray,
    rooms_inferred: list[list[int]] | np.ndarray,
    *,
    cell_size_m: float,
    tmp_dir: Path,
) -> list[str]:
    ensure_src_path()
    from planner.contracts import ReviewValidationRequest
    from planner.review import ReviewPlanner
    from review_bundle_io import write_review_bundle

    step04_dir = tmp_dir / "step04"
    step04_dir.mkdir(parents=True, exist_ok=True)
    np.save(step04_dir / "final_structure_matrix.npy", np.asarray(struct, dtype=np.uint8))
    np.save(step04_dir / "final_rooms_matrix.npy", np.asarray(rooms, dtype=np.int32))
    np.save(step04_dir / "final_rooms_inferred_mask.npy", np.asarray(rooms_inferred, dtype=np.int32))

    bundle_path = write_review_bundle(step04_dir, cell_size_m=float(cell_size_m))
    main_entry, electric_board = suggest_review_markers(np.asarray(struct, dtype=np.uint8))
    result = ReviewPlanner().validate(
        ReviewValidationRequest(
            review_bundle_path=str(bundle_path),
            struct_patch=[],
            main_entry=main_entry,
            electric_board=electric_board,
            require_markers=True,
        )
    )
    return list(result.blocking_errors)


def matrix_checksum(
    struct: list[list[int]] | np.ndarray,
    rooms: list[list[int]] | np.ndarray,
    rooms_inferred: list[list[int]] | np.ndarray,
) -> str:
    import hashlib

    payload = {
        "struct": np.asarray(struct, dtype=int).tolist(),
        "rooms": np.asarray(rooms, dtype=int).tolist(),
        "rooms_inferred": np.asarray(rooms_inferred, dtype=int).tolist(),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return f"sha256:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"


def validate_procedural_payload(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    rooms = payload.get("rooms")
    if not isinstance(rooms, list):
        return ["rooms matrix missing"]

    room_ids = {int(value) for row in rooms for value in row if int(value) > 0}
    metadata = payload.get("rooms_metadata")
    if not isinstance(metadata, dict):
        errors.append("rooms_metadata missing")
    else:
        covered = {int(key) for key in metadata}
        missing = sorted(room_ids - covered)
        if missing:
            errors.append(f"rooms_metadata missing room ids: {missing}")

    errors.extend(review_blocking_errors(payload["struct"]))
    return errors
