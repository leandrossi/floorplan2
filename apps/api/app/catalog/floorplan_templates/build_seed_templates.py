"""Legacy generator for synthetic residential template payloads.

The production catalog is generated offline from ResPlan via
`import_resplan_templates.py`; keep this only as a dev fallback.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

SOURCE_META = {
    "source_name": "ResPlan",
    "source_url": "https://github.com/m-agour/ResPlan",
    "license_notes": "MIT License. Templates normalized in-repo from residential layout research.",
}

CELL_SIZE_M = 0.05
GRID_ROWS = 40
GRID_COLS = 40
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

_EXTERIOR = 0
_WALL = 1
_DOOR = 3
_INTERIOR = 4


def _blank_struct() -> np.ndarray:
    struct = np.full((GRID_ROWS, GRID_COLS), _EXTERIOR, dtype=np.uint8)
    struct[0, :] = _WALL
    struct[-1, :] = _WALL
    struct[:, 0] = _WALL
    struct[:, -1] = _WALL
    return struct


def _carve_room(struct: np.ndarray, room: np.ndarray, r0: int, c0: int, h: int, w: int, room_id: int) -> None:
    struct[r0 : r0 + h, c0 : c0 + w] = _INTERIOR
    room[r0 : r0 + h, c0 : c0 + w] = room_id
    struct[r0, c0 : c0 + w] = _WALL
    struct[r0 + h - 1, c0 : c0 + w] = _WALL
    struct[r0 : r0 + h, c0] = _WALL
    struct[r0 : r0 + h, c0 + w - 1] = _WALL
    door_c = c0 + w // 2
    struct[r0 + h - 1, door_c] = _DOOR


def build_layout(seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    struct = _blank_struct()
    room = np.zeros_like(struct, dtype=np.int32)
    inferred = np.zeros_like(struct, dtype=np.int32)

    layouts = [
        [(2, 2, 10, 12, 1), (2, 16, 10, 10, 2), (14, 2, 8, 8, 3), (14, 12, 8, 10, 4)],
        [(2, 2, 9, 11, 1), (2, 15, 9, 11, 2), (13, 2, 10, 9, 3), (13, 13, 10, 8, 4), (24, 2, 8, 8, 5)],
        [(2, 2, 8, 10, 1), (2, 14, 8, 10, 2), (2, 26, 8, 8, 3), (12, 2, 12, 14, 4), (12, 18, 12, 10, 5)],
        [(2, 2, 11, 12, 1), (2, 16, 11, 10, 2), (2, 28, 8, 6, 3), (14, 2, 10, 12, 4), (14, 16, 10, 10, 5), (26, 2, 8, 8, 6)],
        [(2, 2, 12, 10, 1), (2, 14, 10, 8, 2), (14, 2, 8, 12, 3), (14, 16, 8, 8, 4)],
        [(2, 2, 11, 14, 1), (2, 18, 9, 8, 2), (13, 2, 10, 14, 3), (13, 18, 10, 8, 4)],
        [(2, 2, 22, 24, 1), (2, 28, 8, 8, 2), (12, 28, 10, 8, 3)],
    ]
    boxes = layouts[seed % len(layouts)]
    for r0, c0, h, w, room_id in boxes:
        _carve_room(struct, room, r0, c0, h, w, room_id)

    return struct, room, inferred


_ROOM_FILL_COLORS: list[tuple[int, int, int]] = [
    (255, 255, 255),
    (234, 242, 255),
    (255, 244, 232),
    (236, 252, 238),
    (248, 236, 252),
    (252, 248, 236),
    (236, 248, 252),
    (255, 250, 240),
]

_WALL_RGB = (32, 32, 32)
_DOOR_RGB = (255, 255, 255)
_EXTERIOR_RGB = (255, 255, 255)


def render_floorplan_preview(
    struct: np.ndarray,
    rooms: np.ndarray,
    path: Path,
    *,
    scale: int = 10,
    padding: int = 2,
) -> None:
    """Render a cropped, upscaled floorplan-style PNG from struct + room matrices."""
    import cv2

    struct_arr = np.asarray(struct, dtype=np.uint8)
    rooms_arr = np.asarray(rooms, dtype=np.int32)

    rgb = np.full((*struct_arr.shape, 3), _EXTERIOR_RGB, dtype=np.uint8)

    max_room_id = int(rooms_arr.max()) if rooms_arr.size else 0
    for room_id in range(1, max_room_id + 1):
        color = _ROOM_FILL_COLORS[room_id % len(_ROOM_FILL_COLORS)]
        rgb[rooms_arr == room_id] = color

    rgb[(struct_arr == _INTERIOR) & (rooms_arr == 0)] = (248, 248, 246)
    rgb[struct_arr == _WALL] = _WALL_RGB
    rgb[struct_arr == _DOOR] = _DOOR_RGB

    occupied = struct_arr != _EXTERIOR
    if not occupied.any():
        cropped = rgb
    else:
        rows = np.where(np.any(occupied, axis=1))[0]
        cols = np.where(np.any(occupied, axis=0))[0]
        r0 = max(0, int(rows[0]) - padding)
        r1 = min(struct_arr.shape[0], int(rows[-1]) + padding + 1)
        c0 = max(0, int(cols[0]) - padding)
        c1 = min(struct_arr.shape[1], int(cols[-1]) + padding + 1)
        cropped = rgb[r0:r1, c0:c1]

    bgr = cropped[:, :, ::-1]
    height, width = bgr.shape[:2]
    scaled = cv2.resize(
        bgr,
        (max(width * scale, 1), max(height * scale, 1)),
        interpolation=cv2.INTER_NEAREST,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), scaled)


CATALOG_SPECS: list[dict[str, Any]] = [
    {
        "template_id": "res-1bed-1bath-001",
        "label": "1 dormitorio, 1 bano, living comedor",
        "environment_counts": {"dormitorios": 1, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 0,
    },
    {
        "template_id": "res-1bed-1bath-002",
        "label": "1 dormitorio, 1 bano, living comedor (variante B)",
        "environment_counts": {"dormitorios": 1, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 4,
    },
    {
        "template_id": "res-1bed-1bath-003",
        "label": "1 dormitorio, 1 bano, living comedor (variante C)",
        "environment_counts": {"dormitorios": 1, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 5,
    },
    {
        "template_id": "res-2bed-1bath-001",
        "label": "2 dormitorios, 1 bano, living comedor",
        "environment_counts": {"dormitorios": 2, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 1,
    },
    {
        "template_id": "res-2bed-2bath-001",
        "label": "2 dormitorios, 2 banos, living comedor",
        "environment_counts": {"dormitorios": 2, "banos": 2, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 2,
    },
    {
        "template_id": "res-3bed-1bath-001",
        "label": "3 dormitorios, 1 bano, living comedor",
        "environment_counts": {"dormitorios": 3, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 3,
    },
    {
        "template_id": "res-3bed-2bath-001",
        "label": "3 dormitorios, 2 banos, living comedor",
        "environment_counts": {"dormitorios": 3, "banos": 2, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 1,
    },
    {
        "template_id": "res-4bed-2bath-001",
        "label": "4 dormitorios, 2 banos, living comedor",
        "environment_counts": {"dormitorios": 4, "banos": 2, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 3,
    },
    {
        "template_id": "res-2bed-1bath-lav-001",
        "label": "2 dormitorios, 1 bano, lavadero",
        "environment_counts": {"dormitorios": 2, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 1, "cochera": 0, "oficina_escritorio": 0},
        "seed": 2,
    },
    {
        "template_id": "res-2bed-1bath-coch-001",
        "label": "2 dormitorios, 1 bano, cochera",
        "environment_counts": {"dormitorios": 2, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 1, "oficina_escritorio": 0},
        "seed": 1,
    },
    {
        "template_id": "res-3bed-2bath-coch-001",
        "label": "3 dormitorios, 2 banos, cochera",
        "environment_counts": {"dormitorios": 3, "banos": 2, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 1, "oficina_escritorio": 0},
        "seed": 3,
    },
    {
        "template_id": "res-2bed-1bath-ofic-001",
        "label": "2 dormitorios, 1 bano, oficina",
        "environment_counts": {"dormitorios": 2, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 1},
        "seed": 2,
    },
    {
        "template_id": "res-1bed-1bath-studio-001",
        "label": "Monoambiente",
        "environment_counts": {"dormitorios": 0, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 0, "cochera": 0, "oficina_escritorio": 0},
        "seed": 6,
    },
    {
        "template_id": "res-3bed-1bath-lav-coch-001",
        "label": "3 dormitorios, lavadero, cochera",
        "environment_counts": {"dormitorios": 3, "banos": 1, "cocina": 1, "living_comedor": 1, "lavadero": 1, "cochera": 1, "oficina_escritorio": 0},
        "seed": 3,
    },
]


def template_payload(spec: dict[str, Any]) -> dict[str, Any]:
    struct, rooms, inferred = build_layout(int(spec["seed"]))
    environment_counts = _environment_counts_with_defaults(spec["environment_counts"])
    return {
        "template_id": spec["template_id"],
        "version": 1,
        "label": spec["label"],
        "environment_counts": environment_counts,
        "cell_size_m": CELL_SIZE_M,
        "grid_shape": [int(struct.shape[0]), int(struct.shape[1])],
        "struct": struct.astype(int).tolist(),
        "rooms": rooms.astype(int).tolist(),
        "rooms_inferred": inferred.astype(int).tolist(),
        "preview_image": f"{spec['template_id']}.png",
        **SOURCE_META,
    }


def write_seed_files(root: Path) -> None:
    templates_dir = root / "templates"
    previews_dir = root / "previews"
    templates_dir.mkdir(parents=True, exist_ok=True)
    previews_dir.mkdir(parents=True, exist_ok=True)

    catalog_entries = []
    for spec in CATALOG_SPECS:
        payload = template_payload(spec)
        template_path = templates_dir / f"{spec['template_id']}.json"
        template_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        catalog_entries.append(
            {
                "template_id": spec["template_id"],
                "version": 1,
                "label": spec["label"],
                "environment_counts": payload["environment_counts"],
                "preview_image": payload["preview_image"],
            }
        )
        try:
            preview_path = previews_dir / payload["preview_image"]
            render_floorplan_preview(
                np.asarray(payload["struct"], dtype=np.uint8),
                np.asarray(payload["rooms"], dtype=np.int32),
                preview_path,
            )
        except Exception:
            previews_dir.joinpath(payload["preview_image"]).write_bytes(b"")

    catalog_path = root / "catalog.json"
    catalog_path.write_text(json.dumps({"templates": catalog_entries}, indent=2), encoding="utf-8")


def _environment_counts_with_defaults(counts: dict[str, int]) -> dict[str, int]:
    return {key: int(counts.get(key, 0) or 0) for key in ENVIRONMENT_COUNT_KEYS}


if __name__ == "__main__":
    write_seed_files(Path(__file__).resolve().parent)
