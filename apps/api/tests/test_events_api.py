def test_record_event(client) -> None:
    project_id = client.post("/api/projects", json={}).json()["project_id"]
    response = client.post(
        "/api/events",
        json={
            "event_name": "project_started",
            "project_id": project_id,
            "session_id": "anon-123",
            "properties": {"source": "test"},
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["event_name"] == "project_started"
