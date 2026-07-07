PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _search_payload(**overrides):
    profile = {
        "dormitorios": 2,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 0,
        "cochera": 0,
        "oficina_escritorio": 0,
        "otros": 0,
    }
    profile.update(overrides)
    return {"floor_profiles": [profile]}


def _write_cubicasa_sample(data_root, sample_id: str, space_types: list[str], *, floor_groups: list[list[str]] | None = None) -> None:
    sample_dir = data_root / sample_id
    sample_dir.mkdir(parents=True, exist_ok=True)
    if floor_groups is None:
        svg_text = _svg_text(space_types)
    else:
        svg_text = _multi_floor_svg_text(floor_groups)
    (sample_dir / "model.svg").write_text(svg_text, encoding="utf-8")
    floor_count = len(floor_groups) if floor_groups else 1
    for floor_index in range(1, floor_count + 1):
        (sample_dir / f"F{floor_index}_scaled.png").write_bytes(PNG_BYTES)


def _setup_generated_project(client, floor_count: int = 1) -> tuple[str, list[dict]]:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    client.patch(
        f"/api/projects/{project_id}/qualification",
        json={"property_type": "house", "occupancy_type": "owner"},
    )
    floors_resp = client.put(
        f"/api/projects/{project_id}/floors",
        json={"floor_count": floor_count, "main_floor_index": 0},
    )
    assert floors_resp.status_code == 200
    floors = floors_resp.json()["floors"]
    source = client.patch(
        f"/api/projects/{project_id}/floors/source",
        json={"source_type": "generated"},
    )
    assert source.status_code == 200
    return project_id, floors


def _configure_cubicasa_root(tmp_path, monkeypatch) -> None:
    from app.config import get_settings
    from app.services.cubicasa_floorplan_search import clear_index_cache

    data_root = tmp_path / "cubicasa"
    data_root.mkdir()
    monkeypatch.setenv("CUBICASA_DATA_ROOT", str(data_root))
    get_settings.cache_clear()
    clear_index_cache()


def _seed_exact_samples(data_root, count: int) -> None:
    exact_spaces = ["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"]
    for index in range(count):
        _write_cubicasa_sample(data_root, f"high_quality/{1000 + index}", exact_spaces)


def test_search_requires_generated_source(client, tmp_path, monkeypatch) -> None:
    _configure_cubicasa_root(tmp_path, monkeypatch)
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    floors = client.put(
        f"/api/projects/{project_id}/floors",
        json={"floor_count": 1, "main_floor_index": 0},
    ).json()["floors"]
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "upload"})
    response = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/generated-floorplans",
        json=_search_payload(),
    )
    assert response.status_code == 409


def test_search_and_select_creates_upload(client, tmp_path, monkeypatch) -> None:
    _configure_cubicasa_root(tmp_path, monkeypatch)
    data_root = tmp_path / "cubicasa"
    _write_cubicasa_sample(data_root, "high_quality/13137", ["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"])
    project_id, floors = _setup_generated_project(client, 1)
    floor_id = floors[0]["floor_id"]

    searched = client.post(
        f"/api/projects/{project_id}/floors/{floor_id}/generated-floorplans",
        json=_search_payload(),
    )
    assert searched.status_code == 200
    body = searched.json()
    assert body["variants_returned"] == 1
    assert body["total_candidates_found"] == 1
    assert body["coverage_status"] == "partial"
    assert len(body["candidates"]) == 1
    candidate_id = body["candidates"][0]["candidate_id"]
    preview = client.get(body["candidates"][0]["preview_url"])
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("image/")

    selected = client.post(
        f"/api/projects/{project_id}/floors/{floor_id}/generated-floorplans/{candidate_id}/select",
    )
    assert selected.status_code == 200
    assert selected.json()["validation_status"] == "valid"

    project = client.get(f"/api/projects/{project_id}").json()
    assert project["floors"][0]["status"] == "ready_for_review"


def test_search_returns_only_exact_matches_up_to_limit(client, tmp_path, monkeypatch) -> None:
    _configure_cubicasa_root(tmp_path, monkeypatch)
    data_root = tmp_path / "cubicasa"
    _seed_exact_samples(data_root, 3)
    _write_cubicasa_sample(data_root, "high_quality/9999", ["Bedroom", "Bath", "Kitchen", "LivingRoom"])

    project_id, floors = _setup_generated_project(client, 1)
    response = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/generated-floorplans",
        json=_search_payload(),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total_candidates_found"] == 3
    assert body["variants_returned"] == 3
    assert len(body["candidates"]) == 3
    assert body["coverage_status"] == "partial"


def test_search_zero_exact_matches_returns_similar(client, tmp_path, monkeypatch) -> None:
    _configure_cubicasa_root(tmp_path, monkeypatch)
    data_root = tmp_path / "cubicasa"
    _write_cubicasa_sample(data_root, "high_quality/9999", ["Bedroom", "Bath", "Kitchen", "LivingRoom"])

    project_id, floors = _setup_generated_project(client, 1)
    response = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/generated-floorplans",
        json=_search_payload(),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["candidates"]
    assert body["coverage_status"] == "similar"
    assert body["variants_returned"] >= 1
    assert body["candidates"][0]["match_quality"] != "exact"


def test_generated_batch_processing(client, tmp_path, monkeypatch) -> None:
    _configure_cubicasa_root(tmp_path, monkeypatch)
    data_root = tmp_path / "cubicasa"
    floor_one = ["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"]
    floor_two = ["Bedroom", "Bath", "Kitchen", "LivingRoom"]
    _write_cubicasa_sample(
        data_root,
        "high_quality/13137",
        floor_one,
        floor_groups=[floor_one, floor_two],
    )
    project_id, floors = _setup_generated_project(client, 2)

    searched = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/generated-floorplans",
        json={
            "floor_profiles": [
                {
                    "dormitorios": 2,
                    "banos": 1,
                    "cocina": 1,
                    "living_comedor": 1,
                    "lavadero": 0,
                    "cochera": 0,
                    "oficina_escritorio": 0,
                    "otros": 0,
                },
                {
                    "dormitorios": 1,
                    "banos": 1,
                    "cocina": 1,
                    "living_comedor": 1,
                    "lavadero": 0,
                    "cochera": 0,
                    "oficina_escritorio": 0,
                    "otros": 0,
                },
            ]
        },
    )
    assert searched.status_code == 200
    body = searched.json()
    assert body["variants_returned"] == 1
    candidate = body["candidates"][0]
    assert candidate["sample_floor_count"] == 2
    assert len(candidate["preview_urls"]) == 2
    assert client.get(candidate["preview_urls"][1]).status_code == 200

    candidate_id = candidate["candidate_id"]
    selected = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/generated-floorplans/{candidate_id}/select",
    )
    assert selected.status_code == 200

    project = client.get(f"/api/projects/{project_id}").json()
    assert all(floor["status"] == "source_configured" for floor in project["floors"])

    batch = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert batch.status_code == 200
    assert batch.json()["status"] == "review"


def _svg_text(space_types: list[str]) -> str:
    spaces = "\n".join(
        f'<g class="Space {space_type}"><polygon points="0,0 10,0 10,10 0,10 " /></g>'
        for space_type in space_types
    )
    return f"<svg>{spaces}</svg>"


def _multi_floor_svg_text(floor_groups: list[list[str]]) -> str:
    floors = []
    for index, space_types in enumerate(floor_groups, start=1):
        spaces = "\n".join(
            f'<g class="Space {space_type}"><polygon points="0,0 10,0 10,10 0,10 " /></g>'
            for space_type in space_types
        )
        floors.append(f'<g id="Floor-{index}" class="Floorplan Floor-{index}">{spaces}</g>')
    return f"<svg>{''.join(floors)}</svg>"


def test_search_unavailable_without_data_root(client, tmp_path, monkeypatch) -> None:
    from app.config import get_settings
    from app.services.cubicasa_floorplan_search import clear_index_cache

    missing_root = tmp_path / "missing-cubicasa"
    monkeypatch.setenv("CUBICASA_DATA_ROOT", str(missing_root))
    get_settings.cache_clear()
    clear_index_cache()

    project_id, floors = _setup_generated_project(client, 1)
    response = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/generated-floorplans",
        json=_search_payload(),
    )
    assert response.status_code == 503
