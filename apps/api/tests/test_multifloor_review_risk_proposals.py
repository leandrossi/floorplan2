import json
from pathlib import Path
from uuid import UUID

from planner.contracts import ReviewApprovalResult

from app.db.models.artifact import Artifact
from multifloor_helpers import approve_floor, processed_multifloor_templates, write_review_approved


def _remove_doors_from_floor_bundle(db_session, floor: dict) -> None:
    run_id = UUID(floor["latest_planner_run"]["planner_run_id"])
    bundle = (
        db_session.query(Artifact)
        .filter(Artifact.planner_run_id == run_id, Artifact.kind == "review_bundle")
        .order_by(Artifact.created_at.desc())
        .first()
    )
    assert bundle is not None
    path = Path(str(bundle.storage_uri).removeprefix("file://"))
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["struct"] = [[1 if cell == 3 else cell for cell in row] for row in payload["struct"]]
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_ground_floor_plan_check_requires_door_cell(client, db_session) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    main_floor = next(floor for floor in floors if floor["is_main_floor"])
    upper_floor = next(floor for floor in floors if not floor["is_main_floor"])
    _remove_doors_from_floor_bundle(db_session, main_floor)
    _remove_doors_from_floor_bundle(db_session, upper_floor)

    main_check = client.get(
        f"/api/projects/{project_id}/floors/{main_floor['floor_id']}/review",
        params={"stage": "plan-validation"},
    )
    assert main_check.status_code == 200
    main_validation = main_check.json()["validation"]
    assert "Planta baja needs at least one door before continuing. Mark a door in Plan Check." in main_validation["blocking_errors"]
    assert any(
        item["id"] == "ground_floor_door_required" and item["ok"] is False
        for item in main_validation["checklist"]
    )

    upper_check = client.get(
        f"/api/projects/{project_id}/floors/{upper_floor['floor_id']}/review",
        params={"stage": "plan-validation"},
    )
    assert upper_check.status_code == 200
    assert "Planta baja needs at least one door before continuing. Mark a door in Plan Check." not in upper_check.json()["validation"]["blocking_errors"]


def test_plan_validation_skips_room_name_requirements_until_room_naming(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    main_floor = next(floor for floor in floors if floor["is_main_floor"])

    plan_check = client.get(
        f"/api/projects/{project_id}/floors/{main_floor['floor_id']}/review",
        params={"stage": "plan-validation"},
    )
    assert plan_check.status_code == 200
    plan_validation = plan_check.json()["validation"]
    assert not any("room name" in error.lower() for error in plan_validation["blocking_errors"])
    assert not any(item["id"].startswith("room_names") for item in plan_validation["checklist"])

    room_naming = client.get(
        f"/api/projects/{project_id}/floors/{main_floor['floor_id']}/review",
        params={"stage": "room-naming"},
    )
    assert room_naming.status_code == 200
    room_validation = room_naming.json()["validation"]
    assert any("Room name is required" in error for error in room_validation["blocking_errors"])
    assert any(item["id"] == "room_names_required" and item["ok"] is False for item in room_validation["checklist"])


def test_multifloor_room_names_are_project_wide_unique(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    main_floor = next(floor for floor in floors if floor["is_main_floor"])
    upper_floor = next(floor for floor in floors if not floor["is_main_floor"])

    def _names_for(floor: dict, duplicate_first: bool) -> list[dict]:
        loaded = client.get(
            f"/api/projects/{project_id}/floors/{floor['floor_id']}/review",
            params={"stage": "room-naming"},
        ).json()
        assert loaded["room_candidates"]
        names = []
        for index, candidate in enumerate(loaded["room_candidates"]):
            names.append(
                {
                    "room_key": candidate["room_key"],
                    "name": "Living" if duplicate_first and index == 0 else f"{floor['label']} room {index + 1}",
                }
            )
        return names

    saved_main = client.patch(
        f"/api/projects/{project_id}/floors/{main_floor['floor_id']}/review",
        json={"room_names_json": _names_for(main_floor, True), "struct_patch_json": [], "current_step": "room-naming"},
    )
    assert saved_main.status_code == 200

    saved_upper = client.patch(
        f"/api/projects/{project_id}/floors/{upper_floor['floor_id']}/review",
        json={"room_names_json": _names_for(upper_floor, True), "struct_patch_json": [], "current_step": "room-naming"},
    )
    assert saved_upper.status_code == 200
    validation = saved_upper.json()["validation"]
    assert validation["approval_allowed"] is False
    duplicate_errors = [error for error in validation["blocking_errors"] if 'Duplicate room name "Living"' in error]
    assert duplicate_errors
    assert "Planta baja" in duplicate_errors[0]
    assert "Planta 1" in duplicate_errors[0]
    assert any(item["id"] == "room_names_project_unique" and item["ok"] is False for item in validation["checklist"])

    fixed_names = _names_for(upper_floor, False)
    fixed_names[0]["name"] = "Office"
    fixed_upper = client.patch(
        f"/api/projects/{project_id}/floors/{upper_floor['floor_id']}/review",
        json={"room_names_json": fixed_names, "struct_patch_json": [], "current_step": "room-naming"},
    )
    assert fixed_upper.status_code == 200
    assert not any("Duplicate room name" in error for error in fixed_upper.json()["validation"]["blocking_errors"])


def test_multifloor_floor_review_endpoints(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    floor_id = floors[0]["floor_id"]
    run_id = floors[0]["latest_planner_run"]["planner_run_id"]

    loaded = client.get(f"/api/projects/{project_id}/floors/{floor_id}/review")
    assert loaded.status_code == 200
    assert loaded.json()["floor_id"] == floor_id
    assert loaded.json()["status"] == "draft"

    approve_floor(client, project_id, floor_id, run_id)
    project = client.get(f"/api/projects/{project_id}").json()
    assert project["status"] == "review"

def test_multifloor_plan_check_skips_markers_and_allows_one_panel_floor(client, fake_orchestrator) -> None:
    approval_calls: list[dict] = []

    def _recording_approve(
        *,
        review_bundle_path,
        review_dir,
        struct_patch,
        main_entry,
        electric_board,
        require_markers=True,
    ) -> ReviewApprovalResult:
        approval_calls.append(
            {
                "review_bundle_path": review_bundle_path,
                "main_entry": main_entry,
                "electric_board": electric_board,
                "require_markers": require_markers,
            }
        )
        blocking = []
        if require_markers and main_entry is None:
            blocking.append("Main entry marker is required.")
        if require_markers and electric_board is None:
            blocking.append("Electric board marker is required.")
        return ReviewApprovalResult(
            approved=not blocking,
            review_bundle_path=review_bundle_path,
            review_approved_path=None if blocking else f"{review_dir}/review_approved.json",
            main_entry=main_entry,
            electric_board=electric_board,
            corrected_preview_path=None if blocking else f"{review_dir}/corrected_preview.png",
            blocking_errors=blocking,
            warnings=[],
            checklist=[],
        )

    fake_orchestrator._approve_review_fn = _recording_approve

    project_id, floors = processed_multifloor_templates(client, 2)
    main_floor = next(floor for floor in floors if floor["is_main_floor"])
    upper_floor = next(floor for floor in floors if not floor["is_main_floor"])

    plan_check = client.get(
        f"/api/projects/{project_id}/floors/{upper_floor['floor_id']}/review",
        params={"stage": "plan-validation"},
    )
    assert plan_check.status_code == 200
    plan_body = plan_check.json()
    assert plan_body["main_entry_json"] is None
    assert plan_body["alarm_panel_location_json"] is None
    assert not any("marker" in error.lower() for error in plan_body["validation"]["blocking_errors"])

    main_review = client.get(
        f"/api/projects/{project_id}/floors/{main_floor['floor_id']}/review",
        params={"stage": "main-entry"},
    ).json()
    main_names = [
        {"room_key": candidate["room_key"], "name": f"Main room {index + 1}"}
        for index, candidate in enumerate(main_review["room_candidates"])
    ]
    saved_main = client.patch(
        f"/api/projects/{project_id}/floors/{main_floor['floor_id']}/review",
        json={
            "main_entry_json": main_review["main_entry_json"] or [1, 0],
            "room_names_json": main_names,
            "struct_patch_json": [],
            "current_step": "main-entry",
        },
    )
    assert saved_main.status_code == 200, saved_main.text
    assert saved_main.json()["alarm_panel_location_json"] is None

    upper_review = client.get(
        f"/api/projects/{project_id}/floors/{upper_floor['floor_id']}/review",
        params={"stage": "alarm-panel-location"},
    ).json()
    upper_names = [
        {"room_key": candidate["room_key"], "name": f"Upper room {index + 1}"}
        for index, candidate in enumerate(upper_review["room_candidates"])
    ]
    saved_upper = client.patch(
        f"/api/projects/{project_id}/floors/{upper_floor['floor_id']}/review",
        json={
            "main_entry_json": None,
            "alarm_panel_location_json": upper_review["alarm_panel_location_json"] or [2, 3],
            "room_names_json": upper_names,
            "struct_patch_json": [],
            "current_step": "alarm-panel-location",
        },
    )
    assert saved_upper.status_code == 200, saved_upper.text
    assert saved_upper.json()["main_entry_json"] is None
    assert saved_upper.json()["validation"]["approval_allowed"] is True

    write_review_approved(main_floor["latest_planner_run"]["planner_run_id"])
    approved_main = client.post(f"/api/projects/{project_id}/floors/{main_floor['floor_id']}/review/approve")
    assert approved_main.status_code == 200, approved_main.text
    assert approval_calls[-1]["require_markers"] is False
    assert approved_main.json()["main_entry_json"] is not None
    assert approved_main.json()["alarm_panel_location_json"] is None

    write_review_approved(upper_floor["latest_planner_run"]["planner_run_id"])
    approved_upper = client.post(f"/api/projects/{project_id}/floors/{upper_floor['floor_id']}/review/approve")
    assert approved_upper.status_code == 200, approved_upper.text
    assert approval_calls[-1]["require_markers"] is False
    assert approval_calls[-1]["main_entry"] is None
    assert approved_upper.json()["main_entry_json"] is None
    assert approved_upper.json()["alarm_panel_location_json"] is not None
    assert client.get(f"/api/projects/{project_id}").json()["status"] == "approved"

def test_multifloor_risk_generates_per_floor(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    project = client.get(f"/api/projects/{project_id}").json()
    assert project["status"] == "approved"

    risk = client.post(f"/api/projects/{project_id}/risk")
    assert risk.status_code == 200
    body = risk.json()
    assert len(body["floor_risks"]) == 2
    for floor in floors:
        floor_risk = client.get(f"/api/projects/{project_id}/floors/{floor['floor_id']}/risk")
        assert floor_risk.status_code == 200
        assert floor_risk.json()["floor_id"] == floor["floor_id"]
        assert floor_risk.json()["risk_overlay_url"]


def test_multifloor_proposals_aggregate_sensors_and_cap_hubs(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    proposals = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert proposals.status_code == 200, proposals.text
    cards = proposals.json()["proposals"]
    assert cards
    recommended = next(item for item in cards if item["security_level"] == "recommended")
    assert recommended["device_counts"]["panel"] == 1
    assert recommended["device_counts"]["keyboard"] == 1
    assert recommended["device_counts"]["magnetic"] == 4
    floor_ids = {device["floor_id"] for device in recommended["devices"] if "floor_id" in device}
    assert len(floor_ids) >= 1


def test_review_patch_on_floor_two_does_not_change_floor_one(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    floor_one_id = floors[0]["floor_id"]
    floor_two_id = floors[1]["floor_id"]

    floor_one_before = client.get(f"/api/projects/{project_id}/floors/{floor_one_id}/review").json()
    assert floor_one_before["struct_patch_json"] == []

    patched = client.patch(
        f"/api/projects/{project_id}/floors/{floor_two_id}/review",
        json={"struct_patch_json": [{"x": 5, "y": 6}]},
    )
    assert patched.status_code == 200
    assert patched.json()["struct_patch_json"] == [{"x": 5, "y": 6}]

    floor_one_after = client.get(f"/api/projects/{project_id}/floors/{floor_one_id}/review").json()
    assert floor_one_after["struct_patch_json"] == []


def test_proposals_blocked_until_all_floors_approved(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    approve_floor(client, project_id, floors[0]["floor_id"], floors[0]["latest_planner_run"]["planner_run_id"])

    blocked = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert blocked.status_code == 409
    assert "Approved review missing" in blocked.json()["detail"]


def test_hub_devices_placed_on_main_floor_only(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 2)
    main_floor_id = next(floor["floor_id"] for floor in floors if floor["is_main_floor"])
    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    proposals = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert proposals.status_code == 200
    recommended = next(item for item in proposals.json()["proposals"] if item["security_level"] == "recommended")
    hub_types = {"panel", "keyboard", "siren_indoor", "siren_outdoor"}
    hub_devices = [device for device in recommended["devices"] if device.get("device_type") in hub_types]
    assert hub_devices
    assert all(device["floor_id"] == main_floor_id for device in hub_devices)


def test_hub_policy_recorded_in_metadata(client, db_session) -> None:
    from uuid import UUID

    from app.db.models.proposal import Proposal

    project_id, floors = processed_multifloor_templates(client, 2)
    main_floor_id = next(floor["floor_id"] for floor in floors if floor["is_main_floor"])
    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    proposals = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert proposals.status_code == 200
    recommended = next(item for item in proposals.json()["proposals"] if item["security_level"] == "recommended")

    proposal = db_session.get(Proposal, UUID(recommended["proposal_id"]))
    assert proposal is not None
    hub_policy = (proposal.technical_metadata_json or {}).get("hub_policy")
    assert hub_policy is not None
    assert hub_policy["main_floor_id"] == main_floor_id
    assert "capped_device_types" in hub_policy
    assert "dropped_duplicates" in hub_policy
    assert "synthesized" in hub_policy


def test_multifloor_pricing_uses_aggregated_counts(client, db_session) -> None:
    from app.db.seeds.catalog import seed_catalog

    seed_catalog(db_session)
    db_session.commit()

    project_id, floors = processed_multifloor_templates(client, 2)
    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    proposals = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert proposals.status_code == 200
    recommended = next(item for item in proposals.json()["proposals"] if item["security_level"] == "recommended")
    assert client.post(
        f"/api/projects/{project_id}/proposal-selection",
        json={"proposal_id": recommended["proposal_id"]},
    ).status_code == 200

    snapshot = client.post(
        f"/api/projects/{project_id}/kit-price-snapshots",
        json={"proposal_id": recommended["proposal_id"]},
    )
    assert snapshot.status_code == 200
    line_items = {item["device_type"]: item["quantity"] for item in snapshot.json()["line_items"]}
    for device_type, quantity in recommended["device_counts"].items():
        if quantity <= 0:
            continue
        assert line_items.get(device_type) == quantity


def test_three_floor_template_flow_reaches_proposals(client) -> None:
    project_id, floors = processed_multifloor_templates(client, 3)
    assert len(floors) == 3
    for floor in floors:
        approve_floor(client, project_id, floor["floor_id"], floor["latest_planner_run"]["planner_run_id"])

    assert client.get(f"/api/projects/{project_id}").json()["status"] == "approved"
    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    proposals = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert proposals.status_code == 200
    recommended = next(item for item in proposals.json()["proposals"] if item["security_level"] == "recommended")
    assert recommended["device_counts"]["panel"] == 1
    assert recommended["device_counts"]["keyboard"] == 1
    assert all("floor_id" in device for device in recommended["devices"])
