def test_create_and_get_project(client) -> None:
    created = client.post(
        "/api/projects",
        json={"entry_context": "self_serve"},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "started"
    project_id = body["project_id"]

    fetched = client.get(f"/api/projects/{project_id}")
    assert fetched.status_code == 200
    assert fetched.json()["project_id"] == project_id


def test_save_qualification(client) -> None:
    created = client.post("/api/projects", json={"entry_context": "self_serve"})
    project_id = created.json()["project_id"]

    updated = client.patch(
        f"/api/projects/{project_id}/qualification",
        json={
            "property_type": "house",
            "occupancy_type": "main_residence",
            "objective": "protect_family",
            "city_area": "Lisbon",
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["status"] == "qualified"
    assert body["qualification"]["city_area"] == "Lisbon"
