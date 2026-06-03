from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import app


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


def test_create_project_returns_service_unavailable_when_database_is_down(client) -> None:
    original_override = app.dependency_overrides[get_db]

    class UnavailableDb:
        def add(self, _row) -> None:
            pass

        def flush(self) -> None:
            raise OperationalError("INSERT", {}, Exception("connection refused"))

    def unavailable_db():
        yield UnavailableDb()

    app.dependency_overrides[get_db] = unavailable_db
    try:
        response = client.post(
            "/api/projects",
            headers={"origin": "http://localhost:3000"},
            json={"entry_context": "self_serve"},
        )
    finally:
        app.dependency_overrides[get_db] = original_override

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Database is unavailable. Check DATABASE_URL and ensure Postgres is running.",
    }
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
