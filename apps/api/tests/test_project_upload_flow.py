def test_phase3_flow_without_streamlit(client) -> None:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    assert project["status"] == "started"

    qualified = client.patch(
        f"/api/projects/{project_id}/qualification",
        json={"property_type": "apartment", "city_area": "Porto"},
    ).json()
    assert qualified["status"] == "qualified"

    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
        b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    upload = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", png_bytes, "image/png")},
    ).json()
    assert upload["validation_status"] == "valid"

    run = client.post(
        f"/api/projects/{project_id}/planner-runs",
        json={"floorplan_upload_id": upload["floorplan_upload_id"]},
    ).json()
    assert run["status"] == "succeeded"

    resumed = client.get(f"/api/projects/{project_id}").json()
    assert resumed["status"] == "review"
    assert resumed["active_upload"] is not None
    assert resumed["latest_planner_run"]["status"] == "succeeded"
    assert len(resumed["available_artifacts"]) >= 1

    client.post(
        "/api/events",
        json={"event_name": "processing_succeeded", "project_id": project_id},
    )
