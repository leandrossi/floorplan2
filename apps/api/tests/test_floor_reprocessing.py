from multifloor_helpers import approve_floor, processed_multifloor_templates, setup_multifloor_project


def test_reprocessing_invalidates_downstream_state(client, db_session) -> None:
    from uuid import UUID

    from app.db.models.planner_run import PlannerRun

    project_id, floors = processed_multifloor_templates(client, 2)
    project_uuid = UUID(project_id)
    floor_a_id = floors[0]["floor_id"]
    floor_b_id = floors[1]["floor_id"]
    floor_a_uuid = UUID(floor_a_id)
    original_template_id = floors[0]["template_id"]
    runs_before = (
        db_session.query(PlannerRun)
        .filter(PlannerRun.project_id == project_uuid, PlannerRun.project_floor_id == floor_a_uuid)
        .count()
    )

    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    proposals = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert proposals.status_code == 200
    proposal_id = proposals.json()["proposals"][0]["proposal_id"]
    selected = client.post(
        f"/api/projects/{project_id}/proposal-selection",
        json={"proposal_id": proposal_id},
    )
    assert selected.status_code == 200

    search = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={"dormitorios": 1, "banos": 1, "cocina": 1, "living_comedor": 1},
    )
    candidates = search.json()["candidates"]
    alternate_template = next(
        candidate["template_id"]
        for candidate in candidates
        if candidate["template_id"] != original_template_id
    )
    replaced = client.post(
        f"/api/projects/{project_id}/floors/{floor_a_id}/template-floorplan",
        json={"template_id": alternate_template},
    )
    assert replaced.status_code == 200

    project = client.get(f"/api/projects/{project_id}").json()
    assert project["status"] == "review"
    assert project["selected_proposal_id"] is None

    listed = client.get(f"/api/projects/{project_id}/proposals").json()
    assert listed["proposals"] == []

    floor_a_review = client.get(f"/api/projects/{project_id}/floors/{floor_a_id}/review")
    assert floor_a_review.status_code == 200
    assert floor_a_review.json()["status"] == "draft"

    floor_b_review = client.get(f"/api/projects/{project_id}/floors/{floor_b_id}/review")
    assert floor_b_review.status_code == 200
    assert floor_b_review.json()["status"] == "draft"

    refreshed = client.get(f"/api/projects/{project_id}").json()
    floor_b = next(floor for floor in refreshed["floors"] if floor["floor_id"] == floor_b_id)
    assert client.post(
        f"/api/projects/{project_id}/floors/{floor_b_id}/template-floorplan",
        json={"template_id": floor_b["template_id"]},
    ).status_code == 200
    assert client.post(f"/api/projects/{project_id}/floors/process-batch").status_code == 200
    refreshed = client.get(f"/api/projects/{project_id}").json()
    floor_a = next(floor for floor in refreshed["floors"] if floor["floor_id"] == floor_a_id)
    assert floor_a["template_id"] == alternate_template
    runs_after = (
        db_session.query(PlannerRun)
        .filter(PlannerRun.project_id == project_uuid, PlannerRun.project_floor_id == floor_a_uuid)
        .count()
    )
    assert runs_after > runs_before


def test_reprocessing_clears_price_snapshot(client, db_session) -> None:
    from app.db.seeds.catalog import seed_catalog

    seed_catalog(db_session)
    db_session.commit()

    project_id, floors = processed_multifloor_templates(client, 2)
    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    proposals = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert proposals.status_code == 200
    recommended = proposals.json()["proposals"][0]
    assert client.post(
        f"/api/projects/{project_id}/proposal-selection",
        json={"proposal_id": recommended["proposal_id"]},
    ).status_code == 200
    snapshot = client.post(
        f"/api/projects/{project_id}/kit-price-snapshots",
        json={"proposal_id": recommended["proposal_id"]},
    ).json()
    snapshot_id = snapshot["kit_price_snapshot_id"]

    original_template_id = floors[0]["template_id"]
    search = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={"dormitorios": 1, "banos": 1, "cocina": 1, "living_comedor": 1},
    )
    alternate_template = next(
        candidate["template_id"]
        for candidate in search.json()["candidates"]
        if candidate["template_id"] != original_template_id
    )
    assert client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/template-floorplan",
        json={"template_id": alternate_template},
    ).status_code == 200

    blocked = client.post(
        "/api/checkout-sessions",
        json={
            "project_id": project_id,
            "kit_price_snapshot_id": snapshot_id,
            "customer": {"full_name": "Ada", "email": "ada@example.test"},
            "property": {"address_line1": "Rua Teste 123"},
        },
    )
    assert blocked.status_code == 409
    assert "stale" in blocked.json()["detail"].lower()


def test_reprocessing_requires_other_floor_reapproval(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    floor_a_id = floors[0]["floor_id"]
    original_template_id = floors[0]["template_id"]

    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200

    search = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={"dormitorios": 1, "banos": 1, "cocina": 1, "living_comedor": 1},
    )
    alternate_template = next(
        candidate["template_id"]
        for candidate in search.json()["candidates"]
        if candidate["template_id"] != original_template_id
    )
    assert client.post(
        f"/api/projects/{project_id}/floors/{floor_a_id}/template-floorplan",
        json={"template_id": alternate_template},
    ).status_code == 200

    blocked = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert blocked.status_code == 409
    assert "Approved review missing" in blocked.json()["detail"]


def test_floor_scoped_drawn_creates_run_per_floor(client, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("APP_WORKSPACES_ROOT", str(tmp_path / "workspaces"))

    project_id, floors = setup_multifloor_project(client, 2)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "drawn"})

    for floor in floors:
        created = client.post(
            f"/api/projects/{project_id}/floors/{floor['floor_id']}/drawn-floorplan",
            json={"canvas_preset": "small"},
        )
        assert created.status_code == 200, created.text
        body = created.json()
        assert body["source_type"] == "drawn"
        assert body["status"] == "pending_source"
        assert body["latest_planner_run"]["pipeline_version"] == "drawn"

    blocked = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert blocked.status_code == 409

    project = client.get(f"/api/projects/{project_id}").json()
    for floor in project["floors"]:
        floor_id = floor["floor_id"]
        review = client.get(f"/api/projects/{project_id}/floors/{floor_id}/review?stage=plan-validation")
        assert review.status_code == 200
        bundle = client.get(review.json()["artifacts"]["review_bundle_url"]).json()
        struct = bundle["struct"]
        struct[2][2] = 4
        struct[2][3] = 4
        struct[3][2] = 4
        struct[3][3] = 3
        saved = client.put(
            f"/api/projects/{project_id}/floors/{floor_id}/drawn-floorplan/grid",
            json={"struct": struct},
        )
        assert saved.status_code == 200, saved.text

    batch = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert batch.status_code == 200
    project = client.get(f"/api/projects/{project_id}").json()
    assert all(floor["status"] == "ready_for_review" for floor in project["floors"])
