import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _processed_project(client) -> tuple[str, str]:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    upload = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
    ).json()
    run = client.post(
        f"/api/projects/{project_id}/planner-runs",
        json={"floorplan_upload_id": upload["floorplan_upload_id"]},
    ).json()
    assert run["status"] == "succeeded"
    return project_id, run["planner_run_id"]


def _write_review_bundle(run_id: str) -> Path:
    path = Path(f"/tmp/session_{UUID(run_id).hex}/review/review_bundle.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "grid_shape": [3, 4],
        "cell_size_m": 0.05,
        "struct": [
            [0, 0, 0, 0],
            [3, 4, 4, 1],
            [0, 4, 4, 4],
        ],
        "rooms": [
            [0, 0, 0, 0],
            [0, 1, 1, 99],
            [0, 2, 2, 0],
        ],
        "rooms_inferred": [
            [-3, 0, 0, 0],
            [0, 0, 0, 0],
            [0, 0, 0, -1],
        ],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_review_approval_blocked_without_required_markers(client) -> None:
    project_id, run_id = _processed_project(client)

    loaded = client.get(f"/api/projects/{project_id}/review")
    assert loaded.status_code == 200
    loaded_body = loaded.json()
    assert loaded_body["planner_run_id"] == run_id
    assert loaded_body["status"] == "draft"
    assert loaded_body["main_entry_json"] is None
    assert loaded_body["alarm_panel_location_json"] is None
    assert loaded_body["validation"]["approval_allowed"] is True
    assert "Main entry marker is required." not in loaded_body["validation"]["blocking_errors"]

    blocked = client.post(f"/api/projects/{project_id}/review/approve")
    assert blocked.status_code == 409
    assert "Main entry marker is required." in blocked.json()["detail"]["blocking_errors"]


def test_review_response_derives_room_candidates_from_review_bundle(client) -> None:
    project_id, run_id = _processed_project(client)
    _write_review_bundle(run_id)

    response = client.get(f"/api/projects/{project_id}/review")

    assert response.status_code == 200
    body = response.json()
    assert body["room_candidates"] == [
        {
            "room_key": "room_1",
            "source": "detected",
            "raw_id": 1,
            "required": True,
            "name": None,
        },
        {
            "room_key": "room_2",
            "source": "detected",
            "raw_id": 2,
            "required": True,
            "name": None,
        },
        {
            "room_key": "room_inferred_1",
            "source": "inferred",
            "raw_id": -1,
            "required": True,
            "name": None,
        },
    ]
    assert "room_99" not in {candidate["room_key"] for candidate in body["room_candidates"]}
    assert "room_inferred_3" not in {candidate["room_key"] for candidate in body["room_candidates"]}


def test_review_room_names_allow_empty_draft_but_block_approval(client) -> None:
    project_id, run_id = _processed_project(client)
    _write_review_bundle(run_id)

    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 0],
            "alarm_panel_location_json": [2, 3],
            "room_names_json": [],
            "struct_patch_json": [],
        },
    )

    assert saved.status_code == 200
    validation = saved.json()["validation"]
    assert validation["approval_allowed"] is False
    assert "Room name is required for room_1." in validation["blocking_errors"]
    assert validation["field_errors"]["room_names_json.room_1.name"] == ["Room name is required."]

    approved = client.post(f"/api/projects/{project_id}/review/approve")
    assert approved.status_code == 409
    assert "Room name is required for room_1." in approved.json()["detail"]["blocking_errors"]


def test_review_room_names_block_case_and_whitespace_duplicates(client) -> None:
    project_id, run_id = _processed_project(client)
    _write_review_bundle(run_id)

    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 0],
            "alarm_panel_location_json": [2, 3],
            "room_names_json": [
                {"room_key": "room_1", "name": "Dormitorio"},
                {"room_key": "room_2", "name": " dormitorio  "},
                {"room_key": "room_inferred_1", "name": "Pasillo"},
            ],
            "struct_patch_json": [],
        },
    )

    assert saved.status_code == 200
    body = saved.json()
    assert body["room_candidates"][0]["name"] == "Dormitorio"
    assert body["room_candidates"][1]["name"] == "dormitorio"
    validation = body["validation"]
    assert validation["approval_allowed"] is False
    assert 'Duplicate room name "Dormitorio" is used by room_1, room_2.' in validation["blocking_errors"]
    assert "Room name must be unique." in validation["field_errors"]["room_names_json.room_1.name"]
    assert "Room name must be unique." in validation["field_errors"]["room_names_json.room_2.name"]

    approved = client.post(f"/api/projects/{project_id}/review/approve")
    assert approved.status_code == 409
    assert "Duplicate room name" in approved.json()["detail"]["blocking_errors"][0]


def test_review_approval_allows_complete_unique_room_names(client) -> None:
    project_id, run_id = _processed_project(client)
    _write_review_bundle(run_id)

    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 0],
            "alarm_panel_location_json": [2, 3],
            "room_names_json": [
                {"room_key": "room_1", "name": "Dormitorio"},
                {"room_key": "room_2", "name": "Cocina"},
                {"room_key": "room_inferred_1", "name": "Pasillo"},
            ],
            "struct_patch_json": [],
        },
    )

    assert saved.status_code == 200
    assert saved.json()["validation"]["approval_allowed"] is True

    approved = client.post(f"/api/projects/{project_id}/review/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


def test_proposal_devices_use_saved_room_names(client) -> None:
    project_id, run_id = _processed_project(client)
    _write_review_bundle(run_id)

    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 0],
            "alarm_panel_location_json": [2, 3],
            "room_names_json": [
                {"room_key": "room_1", "name": "Dormitorio"},
                {"room_key": "room_2", "name": "Cocina"},
                {"room_key": "room_inferred_1", "name": "Pasillo"},
            ],
            "struct_patch_json": [],
        },
    )
    assert saved.status_code == 200
    assert client.post(f"/api/projects/{project_id}/review/approve").status_code == 200

    generated = client.post(f"/api/projects/{project_id}/proposals", json={})

    assert generated.status_code == 200
    recommended = next(card for card in generated.json()["proposals"] if card["security_level"] == "recommended")
    labels = [device["label"] for device in recommended["devices"]]
    assert "Panel Dormitorio" in labels
    assert "Keyboard Dormitorio" in labels
    assert "Magnetic Pasillo" in labels
    assert "Magnetic Outdoor" in labels
    assert all(device["display_label"] == device["label"] for device in recommended["devices"])


def test_proposal_generation_blocks_legacy_approved_review_missing_room_names(client, db_session) -> None:
    from app.db.models.artifact import Artifact
    from app.db.models.review import Review

    project_id, run_id = _processed_project(client)
    bundle_path = _write_review_bundle(run_id)

    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 0],
            "alarm_panel_location_json": [2, 3],
            "room_names_json": [],
            "struct_patch_json": [],
        },
    )
    assert saved.status_code == 200

    db_session.expire_all()
    review = db_session.query(Review).filter(Review.project_id == UUID(project_id)).one()
    approved_artifact = Artifact(
        project_id=review.project_id,
        planner_run_id=review.planner_run_id,
        kind="review_approved",
        storage_uri=str(bundle_path.parent / "review_approved.json"),
        mime_type="application/json",
    )
    db_session.add(approved_artifact)
    db_session.flush()
    review.status = "approved"
    review.approved_at = datetime.now(timezone.utc)
    review.approved_artifact_id = approved_artifact.id
    db_session.commit()

    response = client.post(f"/api/projects/{project_id}/proposals", json={})

    assert response.status_code == 409
    assert "Room name is required for room_1." in response.json()["detail"]


def test_review_risk_proposal_flow_reaches_selected_proposal(client, db_session) -> None:
    from app.db.models.proposal import Proposal
    from app.db.models.review import Review

    project_id, _ = _processed_project(client)

    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 2],
            "electric_board_json": [3, 4],
            "struct_patch_json": [{"x": 5, "y": 6}],
        },
    )
    assert saved.status_code == 200
    assert saved.json()["alarm_panel_location_json"] == [3, 4]
    assert saved.json()["electric_board_json"] == [3, 4]
    assert saved.json()["validation"]["approval_allowed"] is True

    approved = client.post(f"/api/projects/{project_id}/review/approve")
    assert approved.status_code == 200
    approved_body = approved.json()
    assert approved_body["status"] == "approved"
    assert approved_body["artifacts"]["approved_artifact_id"] is not None

    risk = client.post(f"/api/projects/{project_id}/risk")
    assert risk.status_code == 200
    risk_body = risk.json()
    assert risk_body["status"] == "ready"
    assert risk_body["artifact_id"] is not None

    generated = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert generated.status_code == 200
    proposal_cards = generated.json()["proposals"]
    assert len(proposal_cards) == 3
    assert {card["security_level"] for card in proposal_cards} == {"basic", "recommended", "maximum"}
    assert all("warnings" not in card for card in proposal_cards)
    assert all("technical_metadata_json" not in card for card in proposal_cards)

    repeated = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert repeated.status_code == 200
    assert [card["security_level"] for card in repeated.json()["proposals"]] == [
        "basic",
        "recommended",
        "maximum",
    ]

    approved_review = db_session.query(Review).filter(Review.project_id == UUID(project_id)).one()
    duplicate = Proposal(
        project_id=approved_review.project_id,
        planner_run_id=approved_review.planner_run_id,
        review_id=approved_review.id,
        security_level="basic",
        planner_security_code="min",
        status="ready",
        device_counts_json={"panel": 1},
        devices_json=[],
        total_devices=1,
        grid_h=10,
        grid_w=12,
    )
    db_session.add(duplicate)
    db_session.commit()

    deduped = client.get(f"/api/projects/{project_id}/proposals")
    assert deduped.status_code == 200
    assert [card["security_level"] for card in deduped.json()["proposals"]] == [
        "basic",
        "recommended",
        "maximum",
    ]

    listed = client.get(f"/api/projects/{project_id}/proposals")
    assert listed.status_code == 200
    recommended = next(
        card for card in listed.json()["proposals"] if card["security_level"] == "recommended"
    )
    assert recommended["is_recommended"] is True
    assert recommended["total_devices"] == 4
    assert recommended["grid_h"] == 10
    assert recommended["grid_w"] == 12
    assert len(recommended["devices"]) == 4
    assert recommended["devices"][0]["cell"] == [0, 1]

    selected = client.post(
        f"/api/projects/{project_id}/proposal-selection",
        json={"proposal_id": recommended["proposal_id"]},
    )
    assert selected.status_code == 200
    assert selected.json()["selected_security_level"] == "recommended"

    resumed = client.get(f"/api/projects/{project_id}").json()
    assert resumed["status"] == "proposal_ready"
    assert resumed["selected_proposal_id"] == recommended["proposal_id"]
    assert resumed["selected_security_level"] == "recommended"


def test_review_autosave_persists_new_review_fields(client, db_session) -> None:
    from app.db.models.projects import Project
    from app.db.models.review import Review

    project_id, _ = _processed_project(client)

    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 2],
            "alarm_panel_location_json": [3, 4],
            "alarm_panel_criteria_json": {
                "same_room_router_electric_confirmed": True,
                "electric_availability_confirmed": True,
            },
            "room_names_json": [
                {"room_key": "room_1", "name": "Dormitorio"},
                {"room_key": "room_inferred_1", "name": "Pasillo"},
            ],
            "current_step": "room-naming",
            "struct_patch_json": [],
        },
    )

    assert saved.status_code == 200
    body = saved.json()
    assert body["alarm_panel_location_json"] == [3, 4]
    assert body["electric_board_json"] == [3, 4]
    assert body["alarm_panel_criteria_json"]["electric_availability_confirmed"] is True
    assert body["room_names_json"][0]["name"] == "Dormitorio"

    db_session.expire_all()
    review = db_session.query(Review).filter(Review.project_id == UUID(project_id)).one()
    assert review.alarm_panel_location_json == [3, 4]
    assert review.electric_board_json == [3, 4]
    assert review.alarm_panel_criteria_json["same_room_router_electric_confirmed"] is True
    assert review.room_names_json[1]["name"] == "Pasillo"
    project = db_session.query(Project).filter(Project.id == UUID(project_id)).one()
    assert project.current_step == "room-naming"


def test_review_autosave_rejects_conflicting_alarm_panel_aliases(client) -> None:
    project_id, _ = _processed_project(client)

    response = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "alarm_panel_location_json": [3, 4],
            "electric_board_json": [5, 6],
            "struct_patch_json": [],
        },
    )

    assert response.status_code == 409
    assert "must match" in response.json()["detail"]


def test_risk_requires_approved_review(client) -> None:
    project_id, _ = _processed_project(client)

    response = client.post(f"/api/projects/{project_id}/risk")

    assert response.status_code == 409
    assert "Approved review not found" in response.json()["detail"]
