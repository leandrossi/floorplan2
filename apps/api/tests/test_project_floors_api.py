import uuid

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _setup_multifloor_project(client, floor_count: int = 2) -> tuple[str, list[dict]]:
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
    return project_id, floors_resp.json()["floors"]


def test_setup_floors_rejects_invalid_count(client) -> None:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    response = client.put(
        f"/api/projects/{project['project_id']}/floors",
        json={"floor_count": 4, "main_floor_index": 0},
    )
    assert response.status_code == 422


def test_setup_floors_creates_expected_rows(client) -> None:
    project_id, floors = _setup_multifloor_project(client, 2)
    assert len(floors) == 2
    assert floors[0]["label"] == "Planta baja"
    assert floors[0]["is_main_floor"] is True

    project = client.get(f"/api/projects/{project_id}").json()
    assert project["floor_count"] == 2
    assert len(project["floors"]) == 2


def test_global_source_applies_to_all_floors(client) -> None:
    project_id, floors = _setup_multifloor_project(client, 2)
    response = client.patch(
        f"/api/projects/{project_id}/floors/source",
        json={"source_type": "upload"},
    )
    assert response.status_code == 200
    body = response.json()
    assert all(floor["source_type"] == "upload" for floor in body["floors"])


def test_setup_floors_rejects_zero(client) -> None:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    response = client.put(
        f"/api/projects/{project['project_id']}/floors",
        json={"floor_count": 0, "main_floor_index": 0},
    )
    assert response.status_code == 422


def test_setup_floors_creates_three_floors(client) -> None:
    project_id, floors = _setup_multifloor_project(client, 3)
    assert len(floors) == 3
    assert [floor["label"] for floor in floors] == ["Planta baja", "Planta 1", "Planta 2"]
    assert sum(1 for floor in floors if floor["is_main_floor"]) == 1
    assert floors[0]["is_main_floor"] is True

    project = client.get(f"/api/projects/{project_id}").json()
    assert project["floor_count"] == 3
    assert project["main_floor_index"] == 0
    assert project["global_source_type"] is None
    assert len(project["floors"]) == 3


def test_main_floor_index_enforced(client) -> None:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    response = client.put(
        f"/api/projects/{project_id}/floors",
        json={"floor_count": 2, "main_floor_index": 1},
    )
    assert response.status_code == 200
    floors = response.json()["floors"]
    assert floors[0]["is_main_floor"] is False
    assert floors[1]["is_main_floor"] is True
    assert client.get(f"/api/projects/{project_id}").json()["main_floor_index"] == 1


def test_upload_rejected_when_global_source_is_drawn(client) -> None:
    project_id, floors = _setup_multifloor_project(client, 2)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "drawn"})
    response = client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/floorplan-uploads",
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Project source is not upload."


def test_batch_processing_requires_all_floors_configured(client) -> None:
    project_id, floors = _setup_multifloor_project(client, 2)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "upload"})
    blocked = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert blocked.status_code == 409

    client.post(
        f"/api/projects/{project_id}/floors/{floors[0]['floor_id']}/floorplan-uploads",
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
    )
    still_blocked = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert still_blocked.status_code == 409


def test_partial_multifloor_upload_is_not_review_ready_even_with_active_upload(client) -> None:
    project_id, floors = _setup_multifloor_project(client, 2)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "upload"})

    uploaded = client.post(
        f"/api/projects/{project_id}/floors/{floors[1]['floor_id']}/floorplan-uploads",
        files={"file": ("floor-2.png", PNG_BYTES, "image/png")},
    )
    assert uploaded.status_code == 200

    project = client.get(f"/api/projects/{project_id}").json()
    assert project["status"] == "qualified"
    assert project["current_step"] == "upload"
    assert project["active_upload"]["floorplan_upload_id"] == uploaded.json()["floorplan_upload_id"]
    assert project["floors"][0]["status"] == "pending_source"
    assert project["floors"][0]["latest_planner_run"] is None
    assert project["floors"][1]["status"] == "source_configured"
    assert project["floors"][1]["latest_planner_run"] is None

    blocked = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert blocked.status_code == 409
    review = client.get(
        f"/api/projects/{project_id}/floors/{floors[1]['floor_id']}/review",
        params={"stage": "plan-validation"},
    )
    assert review.status_code == 409
    assert review.json()["detail"] == "Floor does not have a successful planner run."


def test_pdf_floor_upload_exposes_original_source_without_preview(client) -> None:
    pdf_bytes = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF\n"
    project_id, floors = _setup_multifloor_project(client, 2)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "upload"})

    response = client.post(
        f"/api/projects/{project_id}/floors/{floors[1]['floor_id']}/floorplan-uploads",
        files={"file": ("second-floor.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["preview_url"] is None
    assert body["source_url"]
    assert body["mime_type"] == "application/pdf"
    fetched = client.get(body["source_url"])
    assert fetched.status_code == 200
    assert fetched.headers["content-type"].startswith("application/pdf")


def test_batch_partial_failure_preserves_successful_floors(client, monkeypatch) -> None:
    from app.services.planner_run_service import PlannerRunService

    project_id, floors = _setup_multifloor_project(client, 2)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "upload"})
    for floor in floors:
        uploaded = client.post(
            f"/api/projects/{project_id}/floors/{floor['floor_id']}/floorplan-uploads",
            files={"file": ("plan.png", PNG_BYTES, "image/png")},
        )
        assert uploaded.status_code == 200

    original_create = PlannerRunService.create_and_execute
    calls = {"count": 0}

    def flaky_create_and_execute(self, db, *, project_id, floorplan_upload_id, storage, project_floor_id=None, update_project_status=True):
        calls["count"] += 1
        run = original_create(
            self,
            db,
            project_id=project_id,
            floorplan_upload_id=floorplan_upload_id,
            storage=storage,
            project_floor_id=project_floor_id,
            update_project_status=update_project_status,
        )
        if calls["count"] == 2:
            run.status = "failed"
            run.error_message = "Roboflow timeout"
            db.flush()
        return run

    monkeypatch.setattr(PlannerRunService, "create_and_execute", flaky_create_and_execute)

    failed = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert failed.status_code == 409
    body = failed.json()["detail"]
    assert body["blocking_floor_ids"]
    assert body["processed_floor_ids"]

    project = client.get(f"/api/projects/{project_id}").json()
    statuses = {floor["floor_id"]: floor["status"] for floor in project["floors"]}
    assert statuses[floors[0]["floor_id"]] == "ready_for_review"
    assert statuses[floors[1]["floor_id"]] == "source_configured"

    retry = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert retry.status_code == 200
    project = client.get(f"/api/projects/{project_id}").json()
    assert all(floor["status"] == "ready_for_review" for floor in project["floors"])


def test_upload_batch_exposes_floor_original_and_review_preview(client, db_session) -> None:
    from app.db.models.artifact import Artifact

    project_id, floors = _setup_multifloor_project(client, 2)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "upload"})

    for index, floor in enumerate(floors):
        response = client.post(
            f"/api/projects/{project_id}/floors/{floor['floor_id']}/floorplan-uploads",
            files={"file": (f"floor-{index}.png", PNG_BYTES, "image/png")},
        )
        assert response.status_code == 200
        upload_body = response.json()
        assert upload_body["preview_url"]
        assert upload_body["source_url"]
        assert upload_body["mime_type"] == "image/png"
        assert client.get(upload_body["preview_url"]).status_code == 200
        assert client.get(upload_body["source_url"]).status_code == 200

    processed = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert processed.status_code == 200
    project = processed.json()

    for floor in project["floors"]:
        assert floor["active_upload"]["preview_url"], floor
        assert floor["active_upload"]["source_url"], floor
        assert floor["active_upload"]["mime_type"] == "image/png"
        assert client.get(floor["active_upload"]["preview_url"]).status_code == 200
        assert client.get(floor["active_upload"]["source_url"]).status_code == 200
        assert floor["latest_planner_run"]["planner_run_id"]
        review = client.get(
            f"/api/projects/{project_id}/floors/{floor['floor_id']}/review",
            params={"stage": "plan-validation"},
        )
        assert review.status_code == 200
        artifacts = review.json()["artifacts"]
        assert artifacts["review_bundle_url"]
        assert artifacts["review_preview_url"]
        assert client.get(artifacts["review_bundle_url"]).status_code == 200
        assert client.get(artifacts["review_preview_url"]).status_code == 200

    artifact_rows = db_session.query(Artifact).filter(Artifact.project_id == uuid.UUID(project_id)).all()
    scoped_kinds_by_floor = {
        str(floor["floor_id"]): {
            row.kind for row in artifact_rows if str(row.project_floor_id) == str(floor["floor_id"])
        }
        for floor in project["floors"]
    }
    for kinds in scoped_kinds_by_floor.values():
        assert {"upload", "upload_preview", "review_bundle", "review_preview"}.issubset(kinds)
