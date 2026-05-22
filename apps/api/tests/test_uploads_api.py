def test_upload_valid_png(client) -> None:
    project_id = client.post("/api/projects", json={}).json()["project_id"]
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
        b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    response = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", png_bytes, "image/png")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["validation_status"] == "valid"
    assert body["file_size_bytes"] == len(png_bytes)


def test_upload_rejects_unsupported_file(client) -> None:
    project_id = client.post("/api/projects", json={}).json()["project_id"]
    response = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["validation_status"] == "invalid"
    assert body["validation_error"]
