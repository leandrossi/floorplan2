def test_planner_run_create_and_poll(client) -> None:
    project_id = client.post("/api/projects", json={}).json()["project_id"]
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

    run_resp = client.post(
        f"/api/projects/{project_id}/planner-runs",
        json={"floorplan_upload_id": upload["floorplan_upload_id"]},
    )
    assert run_resp.status_code == 201
    run_body = run_resp.json()
    assert run_body["status"] == "succeeded"
    assert run_body["phase"] == "completed"

    polled = client.get(f"/api/planner-runs/{run_body['planner_run_id']}")
    assert polled.status_code == 200
    assert polled.json()["status"] == "succeeded"
    assert len(polled.json()["artifacts"]) >= 1
