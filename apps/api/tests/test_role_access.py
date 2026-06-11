from __future__ import annotations

from uuid import uuid4


ADMIN_HEADERS = {"X-Admin-Token": "dev-admin-token"}
SALES_HEADERS = {"X-Actor-Role": "sales", "X-Actor-Email": "seller@example.test"}
SUPERVISOR_HEADERS = {"X-Actor-Role": "supervisor", "X-Actor-Email": "lead@example.test"}
SELF_SERVE_CONTEXT_HEADERS = {"X-Entry-Context": "self_serve"}
ASSISTED_CONTEXT_HEADERS = {"X-Entry-Context": "assisted_sales"}


def _assisted_project_payload() -> dict:
    return {
        "customer": {
            "full_name": "Ada Lovelace",
            "email": "ada@example.test",
            "phone": "+351900000000",
        },
        "property": {
            "address_line1": "Rua Teste 123",
            "city": "Lisbon",
            "postal_code": "1000-001",
            "country": "PT",
        },
        "property_type": "house",
        "occupancy_type": "main_residence",
        "objective": "prevent_intrusion",
        "city_area": "Lisbon",
    }


def test_public_project_creation_only_allows_self_serve(client) -> None:
    rejected = client.post("/api/projects", json={"entry_context": "assisted_sales"})
    assert rejected.status_code == 403

    created = client.post("/api/projects", json={})
    assert created.status_code == 201
    assert created.json()["entry_context"] == "self_serve"


def test_sales_routes_require_sales_role(client) -> None:
    assert client.get("/api/sales/projects").status_code == 401
    assert client.get("/api/sales/projects", headers=ADMIN_HEADERS).status_code == 403
    assert client.get("/api/sales/projects", headers=SALES_HEADERS).status_code == 200
    assert client.get("/api/sales/projects", headers=SUPERVISOR_HEADERS).status_code == 403

    checkout = client.post(
        f"/api/sales/projects/{uuid4()}/checkout-link",
        headers=ADMIN_HEADERS,
        json={},
    )
    assert checkout.status_code == 403


def test_admin_routes_allow_admin_token_or_supervisor_but_not_sales(client) -> None:
    assert client.get("/api/admin/projects").status_code == 401
    assert client.get("/api/admin/projects", headers=ADMIN_HEADERS).status_code == 200
    assert client.get("/api/admin/projects", headers=SUPERVISOR_HEADERS).status_code == 200
    assert client.get("/api/admin/projects", headers=SALES_HEADERS).status_code == 403


def test_sales_can_create_assisted_project(client) -> None:
    created = client.post(
        "/api/sales/projects",
        headers=SALES_HEADERS,
        json=_assisted_project_payload(),
    )
    assert created.status_code == 201
    body = created.json()
    assert body["entry_context"] == "assisted_sales"
    assert body["current_step"] == "upload"


def test_public_routes_cannot_open_or_mutate_assisted_projects(client) -> None:
    created = client.post(
        "/api/sales/projects",
        headers=SALES_HEADERS,
        json=_assisted_project_payload(),
    )
    project_id = created.json()["project_id"]

    assert client.get(f"/api/projects/{project_id}").status_code == 403
    assert client.patch(
        f"/api/projects/{project_id}/qualification",
        json={"property_type": "house"},
    ).status_code == 403
    assert client.get(f"/api/projects/{project_id}", headers=SALES_HEADERS).status_code == 200


def test_shared_wizard_routes_require_matching_entry_context(client) -> None:
    self_serve = client.post("/api/projects", json={}).json()
    self_serve_id = self_serve["project_id"]

    self_serve_mismatch = client.get(
        f"/api/projects/{self_serve_id}",
        headers=ASSISTED_CONTEXT_HEADERS,
    )
    assert self_serve_mismatch.status_code == 403

    assisted = client.post(
        "/api/sales/projects",
        headers=SALES_HEADERS,
        json=_assisted_project_payload(),
    )
    assisted_id = assisted.json()["project_id"]

    assisted_mismatch = client.get(
        f"/api/projects/{assisted_id}",
        headers={**SALES_HEADERS, **SELF_SERVE_CONTEXT_HEADERS},
    )
    assert assisted_mismatch.status_code == 403

    assisted_without_sales_actor = client.get(
        f"/api/projects/{assisted_id}",
        headers=ASSISTED_CONTEXT_HEADERS,
    )
    assert assisted_without_sales_actor.status_code == 403

    assisted_supervisor = client.get(
        f"/api/projects/{assisted_id}",
        headers={**SUPERVISOR_HEADERS, **ASSISTED_CONTEXT_HEADERS},
    )
    assert assisted_supervisor.status_code == 403

    assisted_ok = client.get(
        f"/api/projects/{assisted_id}",
        headers={**SALES_HEADERS, **ASSISTED_CONTEXT_HEADERS},
    )
    assert assisted_ok.status_code == 200


def test_sales_project_route_rejects_self_serve_projects(client) -> None:
    created = client.post("/api/projects", json={})
    project_id = created.json()["project_id"]

    response = client.get(f"/api/sales/projects/{project_id}", headers=SALES_HEADERS)
    assert response.status_code == 403
