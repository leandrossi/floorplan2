from __future__ import annotations

import numpy as np

from drawn_floorplan import (
    cell_size_from_doors,
    make_blank_struct,
    normalize_drawn_struct,
)


def test_make_blank_struct_has_exterior_border() -> None:
    struct = make_blank_struct(4, 4)
    assert struct.shape == (6, 6)
    assert int(struct[0, 0]) == 0
    assert int(struct[1, 1]) == 0


def test_normalize_seals_interior_touching_exterior() -> None:
    struct = np.zeros((5, 5), dtype=np.uint8)
    struct[1:4, 1:4] = 4
    normalized, rooms, inferred = normalize_drawn_struct(struct)
    assert normalized.shape == struct.shape
    assert int(rooms.max()) == 0
    assert np.any(inferred < 0)
    assert not np.any((normalized == 4) & (np.pad(normalized == 0, 1)[1:-1, 1:-1]))


def test_normalize_closes_room_corners() -> None:
    struct = np.zeros((7, 7), dtype=np.uint8)
    struct[2:5, 2:5] = 4
    normalized, _rooms, _inferred = normalize_drawn_struct(struct)
    # The 4 diagonal corner cells just outside the interior block must be sealed
    # to wall so the room renders as a complete square (no diagonal leak).
    for r, c in ((1, 1), (1, 5), (5, 1), (5, 5)):
        assert int(normalized[r, c]) == 1
    # No interior cell may stay diagonally adjacent to exterior.
    interior = normalized == 4
    exterior = normalized == 0
    diag = np.zeros_like(interior)
    diag[1:, 1:] |= exterior[:-1, :-1]
    diag[1:, :-1] |= exterior[:-1, 1:]
    diag[:-1, 1:] |= exterior[1:, :-1]
    diag[:-1, :-1] |= exterior[1:, 1:]
    assert not np.any(interior & diag)


def test_cell_size_from_doors_uses_median_span() -> None:
    struct = np.zeros((8, 8), dtype=np.uint8)
    struct[3, 2:5] = 3
    cell_size_m = cell_size_from_doors(struct, reference_door_width_m=0.9, fallback_cell_size_m=0.05)
    assert abs(cell_size_m - 0.3) < 1e-6
