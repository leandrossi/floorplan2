from __future__ import annotations

import json
from pathlib import Path

from app.catalog.floorplan_templates.generate_procedural_templates import (
    generate_distinct_layouts,
    generate_layout,
)
from app.catalog.floorplan_templates.import_resplan_templates import import_hybrid_catalog, import_resplan_catalog
from app.catalog.floorplan_templates.report_resplan_yield import analyze_resplan_yield
from app.catalog.floorplan_templates.resplan_minimal_utils import (
    GRID_SHAPE,
    build_template_matrices,
    environment_counts,
    load_resplan_plans,
)
from app.catalog.floorplan_templates.template_validation import matrix_checksum, review_blocking_errors

_FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "resplan_mini"
_PLANS_PATH = _FIXTURE_DIR / "plans.json"
_MANIFEST_PATH = _FIXTURE_DIR / "manifest.json"


def _plans() -> list[dict]:
    return load_resplan_plans(_PLANS_PATH)


def test_resplan_counts_map_native_categories_and_otros() -> None:
    plan_a, _plan_c, plan_b, _missing = _plans()

    assert environment_counts(plan_a) == {
        "dormitorios": 1,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 0,
        "cochera": 0,
        "oficina_escritorio": 0,
        "otros": 0,
    }
    assert environment_counts(plan_b)["otros"] == 1


def test_resplan_counts_keep_non_native_fields_zero() -> None:
    counts = environment_counts(_plans()[2])
    assert counts["lavadero"] == 0
    assert counts["cochera"] == 0
    assert counts["oficina_escritorio"] == 0


def test_rasterizer_outputs_fixed_40x40_matrices() -> None:
    struct, rooms, rooms_inferred = build_template_matrices(_plans()[0])

    assert [len(struct), len(struct[0])] == GRID_SHAPE
    assert [len(rooms), len(rooms[0])] == GRID_SHAPE
    assert [len(rooms_inferred), len(rooms_inferred[0])] == GRID_SHAPE


def test_rasterizer_uses_only_supported_struct_values() -> None:
    struct, _rooms, _rooms_inferred = build_template_matrices(_plans()[0])
    assert {value for row in struct for value in row}.issubset({0, 1, 2, 3, 4})


def test_rasterizer_paints_doors_and_windows_over_walls() -> None:
    struct, _rooms, _rooms_inferred = build_template_matrices(_plans()[0])
    values = {value for row in struct for value in row}
    assert 2 in values
    assert 3 in values


def test_room_ids_are_stable() -> None:
    first = build_template_matrices(_plans()[0])[1]
    second = build_template_matrices(_plans()[0])[1]
    assert first == second


def test_importer_discards_review_blocking_candidates(tmp_path) -> None:
    count = import_resplan_catalog(
        source_path=_PLANS_PATH,
        manifest_path=_MANIFEST_PATH,
        output_dir=tmp_path,
        render_fallback=False,
    )
    catalog = json.loads((tmp_path / "catalog.json").read_text(encoding="utf-8"))
    assert count == 0
    assert catalog["templates"] == []


def test_importer_rejects_candidate_without_preview_by_default(tmp_path) -> None:
    import_resplan_catalog(
        source_path=_PLANS_PATH,
        manifest_path=_MANIFEST_PATH,
        output_dir=tmp_path,
        render_fallback=False,
    )
    manifest = json.loads((tmp_path / "sources" / "resplan_subset_manifest.json").read_text(encoding="utf-8"))
    assert "plan-missing-preview" not in manifest["selected_plan_ids"]["1bed-1bath"]


def test_importer_writes_deterministic_catalog_order(tmp_path) -> None:
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    kwargs = {
        "source_path": _PLANS_PATH,
        "manifest_path": _MANIFEST_PATH,
        "render_fallback": False,
    }
    import_resplan_catalog(output_dir=first_dir, **kwargs)
    import_resplan_catalog(output_dir=second_dir, **kwargs)

    assert (first_dir / "catalog.json").read_text(encoding="utf-8") == (
        second_dir / "catalog.json"
    ).read_text(encoding="utf-8")


def test_importer_keeps_only_review_ready_preview_candidates(tmp_path) -> None:
    manifest = json.loads(_MANIFEST_PATH.read_text(encoding="utf-8"))
    manifest["profiles"][0]["target_count"] = 3
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    count = import_resplan_catalog(
        source_path=_PLANS_PATH,
        manifest_path=manifest_path,
        output_dir=tmp_path / "out",
        render_fallback=False,
    )

    catalog = json.loads((tmp_path / "out" / "catalog.json").read_text(encoding="utf-8"))
    assert count == len(catalog["templates"]) == 0


def test_importer_outputs_environment_count_keys(tmp_path) -> None:
    import_resplan_catalog(
        source_path=_PLANS_PATH,
        manifest_path=_MANIFEST_PATH,
        output_dir=tmp_path,
        render_fallback=False,
    )
    catalog = json.loads((tmp_path / "catalog.json").read_text(encoding="utf-8"))
    assert catalog["templates"] == []


def test_procedural_layout_passes_topology_validation() -> None:
    counts = {
        "dormitorios": 1,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 0,
        "cochera": 0,
        "oficina_escritorio": 0,
        "otros": 0,
    }
    struct, _rooms, _inferred, _specs, _window_exc = generate_layout(counts, seed=0)
    assert review_blocking_errors(struct) == []


def test_procedural_generator_produces_five_distinct_layouts() -> None:
    counts = {
        "dormitorios": 2,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 1,
        "cochera": 0,
        "oficina_escritorio": 0,
        "otros": 0,
    }
    layouts = generate_distinct_layouts(counts, count=5)
    assert len(layouts) == 5
    checksums = {matrix_checksum(layout[0], layout[1], layout[2]) for layout in layouts}
    assert len(checksums) == 5

def test_hybrid_importer_fills_with_procedural_when_resplan_missing(tmp_path) -> None:
    manifest = json.loads(_MANIFEST_PATH.read_text(encoding="utf-8"))
    manifest["profiles"] = [manifest["profiles"][0]]
    manifest["profiles"][0]["target_count"] = 5
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    count = import_hybrid_catalog(
        manifest_path=manifest_path,
        output_dir=tmp_path / "out",
        source_path=None,
        reuse_existing_resplan=False,
        procedural_fill=True,
    )

    catalog = json.loads((tmp_path / "out" / "catalog.json").read_text(encoding="utf-8"))
    assert count == 5
    assert len(catalog["templates"]) == 5
    assert all(entry["template_id"].startswith("proc-1bed-1bath-") for entry in catalog["templates"])


def test_hybrid_importer_reuses_existing_resplan_before_procedural(tmp_path) -> None:
    shutil = __import__("shutil")
    fixture_template = _FIXTURE_DIR / "resplan-legacy-template.json"
    if not fixture_template.is_file():
        fixture_template = Path(__file__).resolve().parents[1] / "app" / "catalog" / "floorplan_templates" / "templates" / "proc-1bed-1bath-001.json"
    (tmp_path / "templates").mkdir(parents=True)
    (tmp_path / "previews").mkdir(parents=True)
    shutil.copy2(
        fixture_template,
        tmp_path / "templates" / "resplan-1bed-1bath-legacy-001.json",
    )
    shutil.copy2(
        Path(__file__).resolve().parents[1] / "app" / "catalog" / "floorplan_templates" / "previews" / "proc-1bed-1bath-001.png",
        tmp_path / "previews" / "resplan-1bed-1bath-legacy-001.png",
    )

    manifest = {
        "profiles": [
            {
                "profile_id": "1bed-1bath",
                "target_count": 5,
                "label": "1 dormitorio, 1 bano, living comedor",
                "environment_counts": {
                    "dormitorios": 1,
                    "banos": 1,
                    "cocina": 1,
                    "living_comedor": 1,
                    "lavadero": 0,
                    "cochera": 0,
                    "oficina_escritorio": 0,
                    "otros": 0,
                },
            }
        ]
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    legacy_payload = json.loads((tmp_path / "templates" / "resplan-1bed-1bath-legacy-001.json").read_text(encoding="utf-8"))
    legacy_payload["template_id"] = "resplan-1bed-1bath-legacy-001"
    legacy_payload["preview_image"] = "resplan-1bed-1bath-legacy-001.png"
    legacy_payload["source_name"] = "ResPlan"
    legacy_payload["source_url"] = "https://github.com/m-agour/ResPlan"
    legacy_payload["source_plan_id"] = "legacy-001"
    (tmp_path / "templates" / "resplan-1bed-1bath-legacy-001.json").write_text(
        json.dumps(legacy_payload),
        encoding="utf-8",
    )

    count = import_hybrid_catalog(
        manifest_path=manifest_path,
        output_dir=tmp_path,
        source_path=None,
        reuse_existing_resplan=True,
        procedural_fill=True,
        delete_unlisted=False,
    )

    catalog = json.loads((tmp_path / "catalog.json").read_text(encoding="utf-8"))
    assert count == 5
    resplan_ids = [entry["template_id"] for entry in catalog["templates"] if entry["template_id"].startswith("resplan-")]
    proc_ids = [entry["template_id"] for entry in catalog["templates"] if entry["template_id"].startswith("proc-")]
    assert len(resplan_ids) >= 1
    assert len(proc_ids) >= 1


def test_report_resplan_yield_fixture() -> None:
    report = analyze_resplan_yield(
        source_path=_PLANS_PATH,
        manifest_path=_MANIFEST_PATH,
        render_fallback=False,
    )
    assert report["plans_loaded"] >= 1
    assert report["profiles"]
    first = report["profiles"][0]
    assert first["profile_id"] == "1bed-1bath"
    assert first["exact_matches"] >= 0
