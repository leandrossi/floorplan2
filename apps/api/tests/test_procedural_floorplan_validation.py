from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import numpy as np

from app.catalog.floorplan_templates.generate_procedural_templates import (
    GENERATOR_VERSION_DEFAULT,
    enumerate_supported_profiles,
    generate_distinct_layouts,
    template_payload,
)
from app.catalog.floorplan_templates.resplan_minimal_utils import GRID_SHAPE, STRUCT_VALUES, validate_template_matrices
from app.catalog.floorplan_templates.template_validation import matrix_checksum, review_blocking_errors

_CATALOG_DIR = Path(__file__).resolve().parents[1] / "app" / "catalog" / "floorplan_templates"
_EXPECTED_VARIANTS_PER_PROFILE = 5


def _supported_environment_profiles() -> list[dict[str, int]]:
    return enumerate_supported_profiles()


def test_supported_environment_profiles_match_ba_range() -> None:
    profiles = _supported_environment_profiles()

    assert len(profiles) == 720
    assert all(profile["living_comedor"] == 1 for profile in profiles)
    assert {profile["dormitorios"] for profile in profiles} == {0, 1, 2, 3, 4}
    assert {profile["banos"] for profile in profiles} == {1, 2, 3}
    assert {profile["otros"] for profile in profiles} == {0, 1, 2}


def test_procedural_generator_produces_review_valid_variants_for_supported_range() -> None:
    for profile_index, counts in enumerate(_supported_environment_profiles()):
        layouts = generate_distinct_layouts(
            counts,
            count=_EXPECTED_VARIANTS_PER_PROFILE,
            start_seed=profile_index * 100,
        )

        assert len(layouts) == _EXPECTED_VARIANTS_PER_PROFILE, counts

        checksums: set[str] = set()
        for struct, rooms, rooms_inferred, seed, _specs, _window_exc in layouts:
            assert list(struct.shape) == GRID_SHAPE, (counts, seed)
            assert list(rooms.shape) == GRID_SHAPE, (counts, seed)
            assert list(rooms_inferred.shape) == GRID_SHAPE, (counts, seed)
            assert set(np.asarray(struct, dtype=int).reshape(-1)).issubset(STRUCT_VALUES), (counts, seed)
            assert review_blocking_errors(struct) == [], (counts, seed)
            checksums.add(matrix_checksum(struct, rooms, rooms_inferred))

        assert len(checksums) == _EXPECTED_VARIANTS_PER_PROFILE, counts


def test_generated_template_payload_has_required_metadata() -> None:
    counts = _supported_environment_profiles()[42]
    struct, rooms, rooms_inferred, seed, specs, _window_exc = generate_distinct_layouts(
        counts,
        count=1,
        start_seed=4200,
    )[0]
    payload = template_payload(
        template_id="proc-test-001",
        label="test",
        environment_counts=counts,
        struct=struct,
        rooms=rooms,
        rooms_inferred=rooms_inferred,
        seed=seed,
        variant_index=1,
        generator_version=GENERATOR_VERSION_DEFAULT,
    )

    assert payload["variant_index"] == 1
    assert payload["generator_version"] == GENERATOR_VERSION_DEFAULT
    assert payload["generation_seed"] == seed
    assert payload["matrix_checksum"].startswith("sha256:")
    assert payload["validation_status"] == "valid"
    assert payload["source_name"] == "procedural"
    assert payload["rooms_metadata"]
    assert all(str(spec.room_id) in payload["rooms_metadata"] for spec in specs)


def test_generated_matrix_checksum_is_unique_within_profile() -> None:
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
    layouts = generate_distinct_layouts(counts, count=_EXPECTED_VARIANTS_PER_PROFILE, start_seed=99)
    checksums = {matrix_checksum(struct, rooms, inferred) for struct, rooms, inferred, *_rest in layouts}
    assert len(checksums) == _EXPECTED_VARIANTS_PER_PROFILE


def test_static_catalog_templates_have_no_matrix_validation_blockers() -> None:
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))

    assert catalog["templates"]

    for entry in catalog["templates"]:
        template_id = entry["template_id"]
        template = json.loads((_CATALOG_DIR / "templates" / f"{template_id}.json").read_text(encoding="utf-8"))

        validate_template_matrices(template["struct"], template["rooms"], template["rooms_inferred"])
        assert review_blocking_errors(template["struct"]) == [], template_id
        assert template.get("source_name") == "procedural"
        assert template.get("variant_index")
        assert template.get("matrix_checksum")
        assert template.get("rooms_metadata")
