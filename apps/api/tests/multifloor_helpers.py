import json
from pathlib import Path
from uuid import UUID


def setup_multifloor_project(client, floor_count: int = 2) -> tuple[str, list[dict]]:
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


def write_review_approved(run_id: str) -> None:
    path = Path(f"/tmp/session_{UUID(run_id).hex}/review/review_approved.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"struct_patch": []}), encoding="utf-8")


def processed_multifloor_templates(client, floor_count: int = 2) -> tuple[str, list[dict]]:
    project_id, floors = setup_multifloor_project(client, floor_count)
    client.patch(f"/api/projects/{project_id}/floors/source", json={"source_type": "template"})
    seed = client.post(f"/api/projects/{project_id}/template-floorplans/seed")
    assert seed.status_code == 204
    search = client.get(
        f"/api/projects/{project_id}/template-floorplans",
        params={"dormitorios": 2, "banos": 1, "cocina": 1, "living_comedor": 1},
    )
    template_id = search.json()["candidates"][0]["template_id"]
    for floor in floors:
        selected = client.post(
            f"/api/projects/{project_id}/floors/{floor['floor_id']}/template-floorplan",
            json={"template_id": template_id},
        )
        assert selected.status_code == 200
    batch = client.post(f"/api/projects/{project_id}/floors/process-batch")
    assert batch.status_code == 200
    project = client.get(f"/api/projects/{project_id}").json()
    return project_id, project["floors"]


def approve_floor(client, project_id: str, floor_id: str, run_id: str, panel_floor_id: str | None = None) -> None:
    project = client.get(f"/api/projects/{project_id}").json()
    floors = project["floors"]
    floor_meta = next(floor for floor in floors if floor["floor_id"] == floor_id)
    main_floor_id = next((floor["floor_id"] for floor in floors if floor["is_main_floor"]), floors[0]["floor_id"])
    panel_floor_id = panel_floor_id or main_floor_id

    for floor in floors:
        if floor.get("status") == "approved":
            continue
        floor_review = client.get(
            f"/api/projects/{project_id}/floors/{floor['floor_id']}/review",
            params={"stage": "room-naming"},
        ).json()
        floor_room_names = [
            {"room_key": candidate["room_key"], "name": f"{floor['label']} room {index + 1}"}
            for index, candidate in enumerate(floor_review["room_candidates"])
        ]
        named = client.patch(
            f"/api/projects/{project_id}/floors/{floor['floor_id']}/review",
            json={"room_names_json": floor_room_names, "struct_patch_json": [], "current_step": "room-naming"},
        )
        assert named.status_code == 200, named.text

    loaded = client.get(
        f"/api/projects/{project_id}/floors/{floor_id}/review",
        params={"stage": "alarm-panel-location"},
    ).json()
    room_names = [
        {"room_key": candidate["room_key"], "name": f"{floor_meta['label']} room {index + 1}"}
        for index, candidate in enumerate(loaded["room_candidates"])
    ]
    main_entry = (loaded["main_entry_json"] or [1, 0]) if floor_meta["is_main_floor"] else None
    panel = (
        loaded["alarm_panel_location_json"] or loaded["electric_board_json"] or [2, 3]
        if floor_id == panel_floor_id
        else None
    )
    saved = client.patch(
        f"/api/projects/{project_id}/floors/{floor_id}/review",
        json={
            "main_entry_json": main_entry,
            "alarm_panel_location_json": panel,
            "room_names_json": room_names,
            "struct_patch_json": [],
            "current_step": "alarm-panel-location",
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["validation"]["approval_allowed"] is True, saved.json()["validation"]
    write_review_approved(run_id)
    approved = client.post(f"/api/projects/{project_id}/floors/{floor_id}/review/approve")
    assert approved.status_code == 200, approved.text
