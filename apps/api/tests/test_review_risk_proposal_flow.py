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


def test_review_approval_blocked_without_required_markers(client) -> None:
    project_id, run_id = _processed_project(client)

    loaded = client.get(f"/api/projects/{project_id}/review")
    assert loaded.status_code == 200
    loaded_body = loaded.json()
    assert loaded_body["planner_run_id"] == run_id
    assert loaded_body["status"] == "draft"
    assert loaded_body["validation"]["approval_allowed"] is False

    blocked = client.post(f"/api/projects/{project_id}/review/approve")
    assert blocked.status_code == 409
    assert "Main entry marker is required." in blocked.json()["detail"]["blocking_errors"]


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


def test_risk_requires_approved_review(client) -> None:
    project_id, _ = _processed_project(client)

    response = client.post(f"/api/projects/{project_id}/risk")

    assert response.status_code == 409
    assert "Approved review not found" in response.json()["detail"]
