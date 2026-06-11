from app.services.planner_errors import PUBLIC_EXTERNAL_WORKFLOW_MESSAGE


PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_planner_run_create_and_poll(client) -> None:
    project_id = client.post("/api/projects", json={}).json()["project_id"]
    upload = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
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


def test_planner_run_hides_external_workflow_traceback(client, fake_orchestrator) -> None:
    def _fail_run(*, workspace, upload_path, progress_cb=None):
        raise RuntimeError(
            "Traceback (most recent call last): File "
            '"/home/leandrossi/dev/floorplan2/run_workflow_final.py", line 20 '
            "inference_sdk.http.errors.HTTPCallErrorError: 500 Server Error: "
            "Internal Server Error for url: https://serverless.roboflow.com/workflows/floorplan-final-analysis"
        )

    fake_orchestrator._run_processing_fn = _fail_run

    project_id = client.post("/api/projects", json={}).json()["project_id"]
    upload = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
    ).json()

    run_resp = client.post(
        f"/api/projects/{project_id}/planner-runs",
        json={"floorplan_upload_id": upload["floorplan_upload_id"]},
    )

    assert run_resp.status_code == 201
    body = run_resp.json()
    assert body["status"] == "failed"
    assert body["error_code"] == "external_workflow_unavailable"
    assert body["error_message"] == PUBLIC_EXTERNAL_WORKFLOW_MESSAGE
    assert "Traceback" not in body["error_message"]
    assert "serverless.roboflow.com" not in body["error_message"]
