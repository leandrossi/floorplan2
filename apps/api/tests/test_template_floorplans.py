import json
import sys
from pathlib import Path

import cv2
import numpy as np

from app.db.models.floorplan_template import FloorplanTemplate
from app.services.floorplan_template_import_service import FloorplanTemplateImportService

_CATALOG_DIR = Path(__file__).resolve().parents[1] / "app" / "catalog" / "floorplan_templates"
_PROCEDURAL_MANIFEST_PATH = _CATALOG_DIR / "sources" / "procedural_catalog_manifest.json"
_ENVIRONMENT_KEYS = {
    "dormitorios",
    "banos",
    "cocina",
    "living_comedor",
    "lavadero",
    "cochera",
    "oficina_escritorio",
    "otros",
}

_ONE_BED_PARAMS = {
    "dormitorios": 1,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0,
    "otros": 0,
}

_TWO_BED_PARAMS = {
    "dormitorios": 2,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0,
    "otros": 0,
}


def _ensure_catalog() -> None:
    if not (_CATALOG_DIR / "catalog.json").is_file():
        from app.catalog.floorplan_templates.build_seed_templates import write_seed_files

        write_seed_files(_CATALOG_DIR)


def _seed_project(client, db_session) -> str:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    seed = client.post(f"/api/projects/{project['project_id']}/template-floorplans/seed")
    assert seed.status_code == 204
    return project["project_id"]


def test_template_import_and_matching_is_deterministic(client, db_session) -> None:
    _ensure_catalog()
    importer = FloorplanTemplateImportService()
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    count = importer.import_from_catalog_dir(db_session, _CATALOG_DIR)
    assert count == len(catalog["templates"])

    first = importer.search(db_session, counts=_TWO_BED_PARAMS, limit=5)
    second = importer.search(db_session, counts=_TWO_BED_PARAMS, limit=5)
    assert [row[0].template_id for row in first] == [row[0].template_id for row in second]
    assert first[0][3] == "exact"


def test_template_search_reimports_when_catalog_matrix_payload_changes(client, db_session) -> None:
    _ensure_catalog()
    importer = FloorplanTemplateImportService()
    importer.import_from_catalog_dir(db_session, _CATALOG_DIR)
    db_session.commit()
    assert importer.catalog_is_current(db_session, _CATALOG_DIR)

    stale = (
        db_session.query(FloorplanTemplate)
        .filter(FloorplanTemplate.template_id == "proc-2bed-1bath-001")
        .one()
    )
    stale.struct_json = [[0 for _ in range(40)] for _ in range(40)]
    db_session.commit()
    assert importer.catalog_is_current(db_session, _CATALOG_DIR) is False

    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    response = client.get(f"/api/projects/{project['project_id']}/template-floorplans", params=_TWO_BED_PARAMS)
    assert response.status_code == 200

    expected = json.loads(
        (_CATALOG_DIR / "templates" / "proc-2bed-1bath-001.json").read_text(encoding="utf-8")
    )["struct"]
    db_session.expire_all()
    refreshed = (
        db_session.query(FloorplanTemplate)
        .filter(FloorplanTemplate.template_id == "proc-2bed-1bath-001")
        .one()
    )
    assert refreshed.struct_json == expected


def test_template_search_endpoint(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    response = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={"dormitorios": 2, "banos": 1, "cocina": 1, "living_comedor": 1},
    )
    assert response.status_code == 200
    body = response.json()
    candidates = body["candidates"]
    assert len(candidates) >= 1
    assert candidates[0]["template_id"]
    assert body["variants_expected"] == 5
    assert body["variants_returned"] == len(candidates)
    assert body["coverage_status"] in {"full", "partial", "none"}


def test_template_search_auto_seeds_empty_catalog(client, db_session) -> None:
    assert db_session.query(FloorplanTemplate).count() == 0
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    response = client.get(
        f"/api/projects/{project['project_id']}/template-floorplans",
        params={"dormitorios": 2, "banos": 1, "cocina": 1, "living_comedor": 1},
    )
    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert len(candidates) >= 1
    assert db_session.query(FloorplanTemplate).filter(FloorplanTemplate.is_active.is_(True)).count() >= 5


def test_template_search_refreshes_stale_legacy_catalog(client, db_session) -> None:
    stale = FloorplanTemplate(template_id="res-1bed-1bath-studio-001", version=1)
    stale.label = "Monoambiente"
    stale.environment_counts_json = _ONE_BED_PARAMS
    stale.cell_size_m = 0.05
    stale.grid_shape_json = [40, 40]
    stale.struct_json = [[0 for _ in range(40)] for _ in range(40)]
    stale.rooms_json = [[0 for _ in range(40)] for _ in range(40)]
    stale.rooms_inferred_json = [[0 for _ in range(40)] for _ in range(40)]
    stale.preview_asset_path = "res-1bed-1bath-studio-001.png"
    stale.source_name = "ResPlan"
    stale.validation_status = "unknown"
    stale.dormitorios = 1
    stale.banos = 1
    stale.cocina = 1
    stale.living_comedor = 1
    stale.is_active = True
    db_session.add(stale)
    db_session.commit()

    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    response = client.get(f"/api/projects/{project['project_id']}/template-floorplans", params=_ONE_BED_PARAMS)

    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert len(candidates) == 5
    assert all(candidate["template_id"].startswith("proc-1bed-1bath-") for candidate in candidates)
    db_session.expire_all()
    assert (
        db_session.query(FloorplanTemplate)
        .filter(FloorplanTemplate.template_id == "res-1bed-1bath-studio-001")
        .one()
        .is_active
        is False
    )


def test_search_returns_only_exact_matches(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    response = client.get(f"/api/projects/{project_id}/template-floorplans", params=_ONE_BED_PARAMS)
    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert len(candidates) == 5
    assert all(candidate["match_quality"] == "exact" for candidate in candidates)
    assert all("Difiere" not in candidate["match_explanation"] for candidate in candidates)
    assert all(set(candidate["environment_counts"]) == _ENVIRONMENT_KEYS for candidate in candidates)


def test_template_search_returns_five_for_supported_procedural_profile(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    response = client.get(f"/api/projects/{project_id}/template-floorplans", params=_TWO_BED_PARAMS)
    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert len(candidates) == 5
    assert all(candidate["template_id"].startswith("proc-2bed-1bath-") for candidate in candidates)
    assert [candidate["variant_index"] for candidate in candidates] == [1, 2, 3, 4, 5]


def test_template_search_accepts_otros_query_param(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    response = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={**_ONE_BED_PARAMS, "otros": 1},
    )
    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert len(candidates) == 5
    assert candidates[0]["rooms_metadata"]


def test_search_no_fill_when_no_exact_resplan_profile(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    response = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={
            "dormitorios": 5,
            "banos": 3,
            "cocina": 1,
            "living_comedor": 1,
            "lavadero": 0,
            "cochera": 0,
            "oficina_escritorio": 0,
        },
    )
    assert response.status_code == 200
    assert response.json()["candidates"] == []


def test_search_returns_empty_when_no_exact_match(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    response = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={
            "dormitorios": 9,
            "banos": 9,
            "cocina": 9,
            "living_comedor": 9,
            "lavadero": 0,
            "cochera": 0,
            "oficina_escritorio": 0,
        },
    )
    assert response.status_code == 200
    assert response.json()["candidates"] == []


def test_search_is_deterministic_via_endpoint(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    first = client.get(f"/api/projects/{project_id}/template-floorplans", params=_ONE_BED_PARAMS)
    second = client.get(f"/api/projects/{project_id}/template-floorplans", params=_ONE_BED_PARAMS)
    assert first.status_code == 200
    assert second.status_code == 200
    first_ids = [candidate["template_id"] for candidate in first.json()["candidates"]]
    second_ids = [candidate["template_id"] for candidate in second.json()["candidates"]]
    assert first_ids == second_ids


def test_search_defaults_missing_counts_to_zero(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    explicit = client.get(f"/api/projects/{project_id}/template-floorplans", params=_TWO_BED_PARAMS)
    implicit = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={"dormitorios": 2, "banos": 1, "cocina": 1, "living_comedor": 1},
    )
    assert explicit.status_code == 200
    assert implicit.status_code == 200
    explicit_ids = [candidate["template_id"] for candidate in explicit.json()["candidates"]]
    implicit_ids = [candidate["template_id"] for candidate in implicit.json()["candidates"]]
    assert explicit_ids == implicit_ids
    assert all(candidate["match_quality"] == "exact" for candidate in implicit.json()["candidates"])


def test_search_candidates_have_valid_previews(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    response = client.get(f"/api/projects/{project_id}/template-floorplans", params=_ONE_BED_PARAMS)
    assert response.status_code == 200
    for candidate in response.json()["candidates"]:
        assert candidate["preview_url"]
        preview = client.get(candidate["preview_url"])
        assert preview.status_code == 200
        assert preview.headers["content-type"].startswith("image/png")
        assert preview.content


def test_search_ranks_are_sequential(client, db_session) -> None:
    project_id = _seed_project(client, db_session)
    response = client.get(f"/api/projects/{project_id}/template-floorplans", params=_ONE_BED_PARAMS)
    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert [candidate["rank"] for candidate in candidates] == list(range(1, len(candidates) + 1))


def test_catalog_entries_have_matching_template_and_preview() -> None:
    _ensure_catalog()
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    for entry in catalog["templates"]:
        assert (_CATALOG_DIR / "templates" / f"{entry['template_id']}.json").is_file()
        assert (_CATALOG_DIR / "previews" / entry["preview_image"]).is_file()


def test_catalog_environment_counts_include_otros() -> None:
    _ensure_catalog()
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    for entry in catalog["templates"]:
        template = json.loads((_CATALOG_DIR / "templates" / f"{entry['template_id']}.json").read_text(encoding="utf-8"))
        assert set(entry["environment_counts"]) == _ENVIRONMENT_KEYS
        assert set(template["environment_counts"]) == _ENVIRONMENT_KEYS


def test_catalog_templates_have_supported_sources() -> None:
    _ensure_catalog()
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    for entry in catalog["templates"]:
        template = json.loads((_CATALOG_DIR / "templates" / f"{entry['template_id']}.json").read_text(encoding="utf-8"))
        assert template["source_name"] == "procedural"
        assert template["generator_version"]
        assert template["variant_index"]


def test_catalog_templates_are_fixed_40x40() -> None:
    _ensure_catalog()
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    for entry in catalog["templates"]:
        template = json.loads((_CATALOG_DIR / "templates" / f"{entry['template_id']}.json").read_text(encoding="utf-8"))
        assert template["grid_shape"] == [40, 40]
        for key in ("struct", "rooms", "rooms_inferred"):
            assert len(template[key]) == 40
            assert all(len(row) == 40 for row in template[key])


def test_catalog_has_five_templates_per_supported_profile() -> None:
    _ensure_catalog()
    from collections import Counter

    from app.catalog.floorplan_templates.generate_procedural_templates import enumerate_supported_profiles

    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    counts_by_profile = Counter(
        tuple(sorted(entry["environment_counts"].items())) for entry in catalog["templates"]
    )
    assert len(counts_by_profile) == len(enumerate_supported_profiles())
    assert all(count == 5 for count in counts_by_profile.values())
    manifest = json.loads(_PROCEDURAL_MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["templates"] == 3600


def test_catalog_has_only_procedural_template_ids() -> None:
    _ensure_catalog()
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    assert all(entry["template_id"].startswith("proc-") for entry in catalog["templates"])


def test_catalog_previews_exist() -> None:
    _ensure_catalog()
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    previews_dir = _CATALOG_DIR / "previews"
    for entry in catalog["templates"]:
        preview_name = entry["preview_image"]
        assert preview_name
        preview_path = previews_dir / preview_name
        assert preview_path.is_file()
        assert preview_path.stat().st_size > 0


def test_catalog_previews_use_room_type_colors() -> None:
    _ensure_catalog()
    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    previews_dir = _CATALOG_DIR / "previews"
    sample = catalog["templates"][:12]
    for entry in sample:
        image = cv2.imread(str(previews_dir / entry["preview_image"]), cv2.IMREAD_COLOR)
        assert image is not None, entry["template_id"]
        channel_variation = (
            not np.array_equal(image[:, :, 0], image[:, :, 1])
            or not np.array_equal(image[:, :, 1], image[:, :, 2])
        )
        assert channel_variation, entry["template_id"]
        assert len(np.unique(image.reshape(-1, 3), axis=0)) >= 4, entry["template_id"]


def test_catalog_templates_validate_without_structural_blockers(tmp_path) -> None:
    _ensure_catalog()
    repo_src = Path(__file__).resolve().parents[3] / "src"
    if str(repo_src) not in sys.path:
        sys.path.insert(0, str(repo_src))

    from planner.contracts import ReviewValidationRequest
    from planner.review import ReviewPlanner
    from review_bundle_io import write_review_bundle

    from app.services.review_service import ReviewService

    class BundleRef:
        def __init__(self, storage_uri: str) -> None:
            self.storage_uri = storage_uri

    catalog = json.loads((_CATALOG_DIR / "catalog.json").read_text(encoding="utf-8"))
    planner = ReviewPlanner()
    reviews = ReviewService()

    sample = catalog["templates"][::150] or catalog["templates"][:1]
    for entry in sample:
        template_path = _CATALOG_DIR / "templates" / f"{entry['template_id']}.json"
        template = json.loads(template_path.read_text(encoding="utf-8"))
        step04_dir = tmp_path / entry["template_id"] / "step04"
        step04_dir.mkdir(parents=True)
        np.save(step04_dir / "final_structure_matrix.npy", np.asarray(template["struct"], dtype=np.uint8))
        np.save(step04_dir / "final_rooms_matrix.npy", np.asarray(template["rooms"], dtype=np.int32))
        np.save(
            step04_dir / "final_rooms_inferred_mask.npy",
            np.asarray(template["rooms_inferred"], dtype=np.int32),
        )
        bundle_path = write_review_bundle(step04_dir, cell_size_m=float(template["cell_size_m"]))
        main_entry, electric_board = reviews._suggest_markers(BundleRef(str(bundle_path)))  # noqa: SLF001

        result = planner.validate(
            ReviewValidationRequest(
                review_bundle_path=str(bundle_path),
                struct_patch=[],
                main_entry=main_entry,
                electric_board=electric_board,
                require_markers=True,
            )
        )

        assert result.blocking_errors == [], entry["template_id"]


def test_template_select_creates_template_pipeline_run(client) -> None:
    from multifloor_helpers import setup_multifloor_project

    project_id, floors = setup_multifloor_project(client, 1)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "template"})
    client.post(f"/api/projects/{project_id}/template-floorplans/seed")
    search = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params=_TWO_BED_PARAMS,
    )
    template_id = search.json()["candidates"][0]["template_id"]
    selected = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/template-floorplan",
        json={"template_id": template_id},
    )
    assert selected.status_code == 200
    body = selected.json()
    assert body["status"] == "ready_for_review"
    assert body["latest_planner_run"]["pipeline_version"] == "template"

    review = client.get(f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/review")
    assert review.status_code == 200
    assert review.json()["artifacts"]["review_bundle_url"]

    bundle_url = review.json()["artifacts"]["review_bundle_url"]
    bundle = client.get(bundle_url)
    assert bundle.status_code == 200
    bundle_doc = bundle.json()
    assert bundle_doc["grid_shape"] == [40, 40]
    assert bundle_doc["step04_dir"]
    assert bundle_doc.get("preview_image")
    assert {value for row in bundle_doc["struct"] for value in row}.issubset({0, 1, 2, 3, 4})
    assert len(bundle_doc["rooms"]) == 40
    assert len(bundle_doc["rooms_inferred"]) == 40

    import sys
    from pathlib import Path

    repo_src = Path(__file__).resolve().parents[3] / "src"
    if str(repo_src) not in sys.path:
        sys.path.insert(0, str(repo_src))
    from infrastructure.review_bundle_adapter import ReviewBundleAdapter

    loaded = ReviewBundleAdapter().load(Path(bundle_doc["step04_dir"]) / "review_bundle.json")
    assert loaded.struct.shape == (40, 40)


def test_first_two_bed_template_selection_materializes_without_structural_blockers(client) -> None:
    from multifloor_helpers import setup_multifloor_project

    repo_src = Path(__file__).resolve().parents[3] / "src"
    if str(repo_src) not in sys.path:
        sys.path.insert(0, str(repo_src))

    from planner.contracts import ReviewValidationRequest
    from planner.review import ReviewPlanner

    from app.services.review_service import ReviewService

    class BundleRef:
        def __init__(self, storage_uri: str) -> None:
            self.storage_uri = storage_uri

    project_id, floors = setup_multifloor_project(client, 1)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "template"})
    seed = client.post(f"/api/projects/{project_id}/template-floorplans/seed")
    assert seed.status_code == 204

    search = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params=_TWO_BED_PARAMS,
    )
    assert search.status_code == 200
    first_candidate = search.json()["candidates"][0]
    assert first_candidate["template_id"] == "proc-2bed-1bath-001"

    selected = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/template-floorplan",
        json={"template_id": first_candidate["template_id"]},
    )
    assert selected.status_code == 200

    review = client.get(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/review?stage=plan-validation"
    )
    assert review.status_code == 200
    bundle_response = client.get(review.json()["artifacts"]["review_bundle_url"])
    assert bundle_response.status_code == 200
    bundle_doc = bundle_response.json()
    bundle_path = Path(bundle_doc["step04_dir"]) / "review_bundle.json"

    reviews = ReviewService()
    main_entry, electric_board = reviews._suggest_markers(BundleRef(str(bundle_path)))  # noqa: SLF001
    result = ReviewPlanner().validate(
        ReviewValidationRequest(
            review_bundle_path=str(bundle_path),
            struct_patch=[],
            main_entry=main_entry,
            electric_board=electric_board,
            require_markers=True,
        )
    )

    assert result.blocking_errors == [], first_candidate["template_id"]


def test_template_preview_endpoint_serves_png(client, db_session) -> None:
    _ensure_catalog()
    importer = FloorplanTemplateImportService()
    importer.import_from_catalog_dir(db_session, _CATALOG_DIR)
    db_session.commit()

    response = client.get("/api/catalog/floorplan-templates/proc-2bed-1bath-001/preview")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content


def test_template_preview_endpoint_returns_404_for_unknown_template(client) -> None:
    response = client.get("/api/catalog/floorplan-templates/does-not-exist/preview")
    assert response.status_code == 404


def test_invalid_template_fails_import(db_session, tmp_path) -> None:
    catalog_dir = tmp_path / "catalog"
    templates_dir = catalog_dir / "templates"
    templates_dir.mkdir(parents=True)
    (catalog_dir / "catalog.json").write_text(
        json.dumps({"templates": [{"template_id": "bad-001", "version": 1, "label": "Bad"}]}),
        encoding="utf-8",
    )
    (templates_dir / "bad-001.json").write_text(
        json.dumps({"environment_counts": {"dormitorios": 1}}),
        encoding="utf-8",
    )

    importer = FloorplanTemplateImportService()
    assert importer.import_from_catalog_dir(db_session, catalog_dir) == 0
    assert db_session.query(FloorplanTemplate).filter(FloorplanTemplate.template_id == "bad-001").count() == 0
