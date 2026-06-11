from __future__ import annotations

import json
from pathlib import Path

import pytest


def test_create_drawn_floorplan_and_save_grid(client, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("APP_WORKSPACES_ROOT", str(tmp_path / "workspaces"))

    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    client.patch(
        f"/api/projects/{project_id}/qualification",
        json={"property_type": "house", "city_area": "Test"},
    )

    created = client.post(
        f"/api/projects/{project_id}/drawn-floorplan",
        json={"canvas_preset": "small"},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["status"] == "review"
    assert body["latest_planner_run"]["pipeline_version"] == "drawn"

    review = client.get(f"/api/projects/{project_id}/review").json()
    assert review["floorplan_source"] == "drawn"
    bundle_url = review["artifacts"]["review_bundle_url"]
    assert bundle_url

    bundle_response = client.get(bundle_url)
    assert bundle_response.status_code == 200
    bundle = bundle_response.json()
    struct = bundle["struct"]
    struct[2][2] = 4
    struct[2][3] = 4
    struct[3][2] = 4
    struct[3][3] = 3
    struct[2][1] = 0

    saved = client.put(
        f"/api/projects/{project_id}/drawn-floorplan/grid",
        json={"struct": struct},
    )
    assert saved.status_code == 200, saved.text
    saved_body = saved.json()
    assert saved_body["grid_shape"] == [len(struct), len(struct[0])]
    assert saved_body["cell_size_m"] > 0

    refreshed = client.get(f"/api/projects/{project_id}/review").json()
    assert refreshed["floorplan_source"] == "drawn"
    assert refreshed["struct_patch_json"] == []


def test_review_room_candidates_include_inferred_only_bundle(client, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("APP_WORKSPACES_ROOT", str(tmp_path / "workspaces"))

    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    client.post(f"/api/projects/{project_id}/drawn-floorplan", json={"canvas_preset": "small"})

    review = client.get(f"/api/projects/{project_id}/review").json()
    bundle_url = review["artifacts"]["review_bundle_url"]
    bundle = client.get(bundle_url).json()
    struct = bundle["struct"]
    struct[2][2] = 4
    struct[2][3] = 4
    struct[3][2] = 4
    struct[3][3] = 4
    struct[2][1] = 0
    struct[3][1] = 3
    client.put(f"/api/projects/{project_id}/drawn-floorplan/grid", json={"struct": struct})

    review = client.get(f"/api/projects/{project_id}/review").json()
    inferred_candidates = [item for item in review["room_candidates"] if item["source"] == "inferred"]
    assert inferred_candidates
