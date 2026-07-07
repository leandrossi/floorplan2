from __future__ import annotations

import numpy as np

from app.catalog.floorplan_templates.generate_procedural_templates import build_rooms_metadata, room_specs_from_counts
from app.catalog.floorplan_templates.layout_graph_first import generate_graph_first_layout
from app.catalog.floorplan_templates.layout_modules import generate_module_layout
from app.catalog.floorplan_templates.visual_quality import checklist_for_room_count, score_visual_quality


def test_studio_module_passes_visual_checklist() -> None:
    layout = generate_module_layout(
        {
            "dormitorios": 0,
            "banos": 1,
            "cocina": 0,
            "living_comedor": 1,
            "lavadero": 0,
            "cochera": 0,
            "oficina_escritorio": 0,
            "otros": 0,
        },
        seed=1,
    )
    assert layout is not None
    struct, rooms, _inferred, specs, _ = layout
    metadata = build_rooms_metadata(specs)
    result = score_visual_quality(struct, rooms, metadata)
    assert result.passed, result.failures


def test_graph_first_two_bed_passes_visual_checklist() -> None:
    counts = {
        "dormitorios": 2,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 0,
        "cochera": 0,
        "oficina_escritorio": 0,
        "otros": 0,
    }
    struct, rooms, _inferred, specs, _ = generate_graph_first_layout(counts, seed=1)
    metadata = build_rooms_metadata(specs)
    result = score_visual_quality(struct, rooms, metadata)
    assert result.passed, result.failures


def test_checklist_scales_doors_for_studio() -> None:
    checklist = checklist_for_room_count(2)
    assert checklist.min_interior_doors == 1
    checklist_full = checklist_for_room_count(4)
    assert checklist_full.min_interior_doors == 2


def test_shared_wall_door_detection() -> None:
    struct = np.zeros((10, 10), dtype=np.uint8)
    rooms = np.zeros((10, 10), dtype=np.int32)
    struct[1:9, 1:9] = 1
    struct[2:8, 2:8] = 4
    rooms[2:8, 2:8] = 1
    struct[2:5, 5:8] = 4
    rooms[2:5, 5:8] = 2
    struct[4, 5] = 3
    specs = room_specs_from_counts(
        {
            "dormitorios": 1,
            "banos": 1,
            "cocina": 0,
            "living_comedor": 1,
            "lavadero": 0,
            "cochera": 0,
            "oficina_escritorio": 0,
            "otros": 0,
        }
    )
    metadata = build_rooms_metadata(specs)
    result = score_visual_quality(struct, rooms, metadata)
    assert result.metrics["shared_wall_doors"] >= 1
