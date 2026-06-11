from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from uuid import UUID

from app.adapters.email import LoggingEmailAdapter
from app.db.models.catalog import PriceCatalogItem, Product
from app.db.models.checkout import Email, Order
from app.db.models.events import Event
from app.db.models.pricing import KitPriceSnapshot
from app.db.models.projects import Project
from app.db.seeds.catalog import seed_catalog
from app.deps import get_email_adapter
from app.main import app

ADMIN_HEADERS = {"X-Admin-Token": "dev-admin-token"}
SALES_HEADERS = {"X-Actor-Role": "sales", "X-Actor-Email": "seller@example.test"}
PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _signed_manual_payload(payload: dict) -> tuple[bytes, dict[str, str]]:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    signature = hmac.new(b"manual-test-secret", raw, hashlib.sha256).hexdigest()
    return raw, {"x-manual-signature": signature, "content-type": "application/json"}


def _webhook_payload(checkout: dict, *, event_id: str = "evt_admin_paid") -> dict:
    return {
        "event_id": event_id,
        "event_type": "payment.paid",
        "provider_session_id": checkout["provider_session_id"],
        "payment_reference": f"pay_{event_id}",
        "status": "paid",
        "amount_cents": checkout["amount_cents"],
        "currency": checkout["currency"],
        "occurred_at": datetime.now(timezone.utc).isoformat(),
    }


def _assisted_project(client) -> str:
    created = client.post(
        "/api/admin/projects",
        headers=ADMIN_HEADERS,
        json={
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
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["entry_context"] == "assisted_sales"
    return body["project_id"]


def _priced_assisted_project(client, db_session) -> tuple[str, dict]:
    seed_catalog(db_session)
    db_session.commit()
    project_id = _assisted_project(client)
    upload = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        headers=SALES_HEADERS,
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
    ).json()
    run = client.post(
        f"/api/projects/{project_id}/planner-runs",
        headers=SALES_HEADERS,
        json={"floorplan_upload_id": upload["floorplan_upload_id"]},
    ).json()
    assert run["status"] == "succeeded"
    assert client.patch(
        f"/api/projects/{project_id}/review",
        headers=SALES_HEADERS,
        json={
            "main_entry_json": [1, 2],
            "electric_board_json": [3, 4],
            "struct_patch_json": [],
        },
    ).status_code == 200
    assert client.post(f"/api/projects/{project_id}/review/approve", headers=SALES_HEADERS).status_code == 200
    assert client.post(f"/api/projects/{project_id}/risk", headers=SALES_HEADERS).status_code == 200
    proposals = client.post(f"/api/projects/{project_id}/proposals", headers=SALES_HEADERS, json={}).json()["proposals"]
    recommended = next(row for row in proposals if row["security_level"] == "recommended")
    assert client.post(
        f"/api/projects/{project_id}/proposal-selection",
        headers=SALES_HEADERS,
        json={"proposal_id": recommended["proposal_id"]},
    ).status_code == 200
    snapshot = client.post(
        f"/api/projects/{project_id}/kit-price-snapshots",
        headers=SALES_HEADERS,
        json={"proposal_id": recommended["proposal_id"]},
    )
    assert snapshot.status_code == 200
    return project_id, snapshot.json()


def _checkout_link(client, project_id: str, snapshot_id: str | None = None) -> dict:
    response = client.post(
        f"/api/admin/projects/{project_id}/checkout-link",
        headers=ADMIN_HEADERS,
        json={"kit_price_snapshot_id": snapshot_id} if snapshot_id else {},
    )
    assert response.status_code == 200
    return response.json()["checkout"]


def _paid_admin_order(client, db_session, *, fail_email: bool = False) -> tuple[str, str]:
    project_id, snapshot = _priced_assisted_project(client, db_session)
    checkout = _checkout_link(client, project_id, snapshot["kit_price_snapshot_id"])
    if fail_email:
        app.dependency_overrides[get_email_adapter] = lambda: LoggingEmailAdapter(fail_sends=True)
    raw, headers = _signed_manual_payload(_webhook_payload(checkout))
    paid = client.post("/api/webhooks/payments/manual", content=raw, headers=headers)
    assert paid.status_code == 200
    return project_id, paid.json()["order_id"]


def test_admin_endpoints_require_token(client) -> None:
    assert client.get("/api/admin/orders").status_code == 401
    assert client.get("/api/admin/projects").status_code == 401


def test_admin_can_manage_catalog_products_and_prices(client, db_session) -> None:
    seed_catalog(db_session)
    db_session.commit()

    listing = client.get("/api/admin/catalog", headers=ADMIN_HEADERS)
    assert listing.status_code == 200
    assert listing.json()["products"]

    created = client.post(
        "/api/admin/catalog/products",
        headers=ADMIN_HEADERS,
        json={
            "sku": "TEST-GLASS-001",
            "device_type": "glass_break",
            "name": "Glass break sensor",
            "description": "Acoustic glass break detector",
            "category": "sensor",
            "currency": "EUR",
            "unit_price_cents": 4200,
        },
    )
    assert created.status_code == 201
    product = created.json()
    assert product["catalog_status"] == "ready"
    assert product["active_prices"][0]["unit_price_cents"] == 4200

    repriced = client.post(
        f"/api/admin/catalog/products/{product['product_id']}/prices",
        headers=ADMIN_HEADERS,
        json={"currency": "EUR", "unit_price_cents": 5100},
    )
    assert repriced.status_code == 200
    assert repriced.json()["active_prices"][0]["unit_price_cents"] == 5100

    disabled = client.patch(
        f"/api/admin/catalog/products/{product['product_id']}",
        headers=ADMIN_HEADERS,
        json={"active": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["catalog_status"] == "inactive"

    db_session.expire_all()
    row = db_session.query(Product).filter(Product.sku == "TEST-GLASS-001").one()
    prices = db_session.query(PriceCatalogItem).filter(PriceCatalogItem.product_id == row.id).all()
    assert row.active is False
    assert [price.unit_price_cents for price in prices if price.active] == [5100]
    assert db_session.query(Event).filter(Event.event_name == "admin_catalog_price_created").count() == 1


def test_admin_can_list_and_inspect_paid_order(client, db_session) -> None:
    project_id, order_id = _paid_admin_order(client, db_session)

    orders = client.get("/api/admin/orders", headers=ADMIN_HEADERS)
    assert orders.status_code == 200
    assert orders.json()["orders"][0]["order_id"] == order_id
    assert orders.json()["orders"][0]["payment_status"] == "paid"

    detail = client.get(f"/api/admin/orders/{order_id}", headers=ADMIN_HEADERS)
    assert detail.status_code == 200
    body = detail.json()
    assert body["project_id"] == project_id
    assert body["customer"]["email"] == "ada@example.test"
    assert body["property"]["address_line1"] == "Rua Teste 123"
    assert body["line_items"]
    assert body["paid_line_items"]
    assert body["price_revision"]["price_revision_status"] == "original"
    assert body["price_revision"]["paid_total_cents"] == body["total_cents"]
    assert body["artifacts"]
    assert body["floorplans"]["source"] == "uploaded"
    assert body["floorplans"]["original"]["url"].startswith("/api/artifacts/")
    assert body["floorplans"]["corrected"]["url"].startswith("/api/artifacts/")
    assert body["floorplans"]["matrix_preview"]["url"].startswith("/api/artifacts/")
    assert body["floorplans"]["final_with_devices"]["url"].startswith("/api/artifacts/")
    assert body["floorplans"]["final_with_devices"]["kind"] == "proposal_overlay"
    assert body["payment_status"] == "paid"
    assert body["fulfillment_status"] == "new"
    assert body["email_attempts"][0]["status"] == "sent"

    floorplan_response = client.get(body["floorplans"]["original"]["url"])
    assert floorplan_response.status_code == 200
    assert floorplan_response.headers["content-type"] == "image/png"

    matrix = client.get(f"/api/admin/orders/{order_id}/matrix", headers=ADMIN_HEADERS)
    assert matrix.status_code == 200
    matrix_body = matrix.json()
    assert matrix_body["pipeline"] in {"detected", "drawn"}
    assert matrix_body["can_edit"] is True
    assert isinstance(matrix_body["struct"], list)


def test_admin_matrix_correction_recalculates_price_and_keeps_paid_snapshot(client, db_session) -> None:
    project_id, order_id = _paid_admin_order(client, db_session)

    before = client.get(f"/api/admin/orders/{order_id}", headers=ADMIN_HEADERS).json()
    paid_snapshot_id = before["kit_price_snapshot_id"]
    paid_total = before["total_cents"]

    response = client.post(
        f"/api/admin/orders/{order_id}/matrix",
        headers=ADMIN_HEADERS,
        json={"pipeline": "detected", "struct_patch_json": []},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["price"]["paid_total_cents"] == paid_total
    assert body["price"]["price_revision_status"] == "price_adjusted"
    assert body["price"]["revised_total_cents"] == body["price"]["paid_total_cents"] + body["price"]["price_delta_cents"]
    assert body["floorplans"]["final_with_devices"]["kind"] == "proposal_overlay"

    after = client.get(f"/api/admin/orders/{order_id}", headers=ADMIN_HEADERS).json()
    assert after["kit_price_snapshot_id"] == paid_snapshot_id
    assert after["total_cents"] == paid_total
    assert after["price_revision"]["price_revision_status"] == "price_adjusted"
    assert after["paid_line_items"]

    db_session.expire_all()
    order = db_session.get(Order, UUID(order_id))
    assert order.kit_price_snapshot_id == UUID(paid_snapshot_id)
    assert order.active_kit_price_snapshot_id is not None
    assert order.active_kit_price_snapshot_id != UUID(paid_snapshot_id)
    assert order.active_proposal_id is not None
    assert order.revised_by == "admin"

    project = db_session.get(Project, UUID(project_id))
    assert project.status == "paid"

    event = db_session.query(Event).filter(Event.event_name == "admin_order_matrix_corrected").one()
    assert event.properties_json["order_id"] == order_id
    assert event.properties_json["paid_total_cents"] == paid_total


def test_admin_matrix_correction_blocked_after_scheduling(client, db_session) -> None:
    _, order_id = _paid_admin_order(client, db_session)
    assert client.patch(
        f"/api/admin/orders/{order_id}/fulfillment",
        headers=ADMIN_HEADERS,
        json={"fulfillment_status": "scheduled"},
    ).status_code == 200

    matrix = client.get(f"/api/admin/orders/{order_id}/matrix", headers=ADMIN_HEADERS).json()
    assert matrix["can_edit"] is False
    assert matrix["edit_blocked_reason"]

    blocked = client.post(
        f"/api/admin/orders/{order_id}/matrix",
        headers=ADMIN_HEADERS,
        json={"pipeline": "detected", "struct_patch_json": []},
    )
    assert blocked.status_code == 409

    db_session.expire_all()
    order = db_session.get(Order, UUID(order_id))
    assert order.price_revision_status == "original"
    assert order.active_kit_price_snapshot_id is None


def test_admin_matrix_correction_requires_admin_token(client, db_session) -> None:
    _, order_id = _paid_admin_order(client, db_session)
    assert client.get(f"/api/admin/orders/{order_id}/matrix").status_code == 401
    assert client.post(
        f"/api/admin/orders/{order_id}/matrix",
        json={"pipeline": "detected", "struct_patch_json": []},
    ).status_code == 401


def test_admin_fulfillment_queue_shows_customer_property_and_kit(client, db_session) -> None:
    _, order_id = _paid_admin_order(client, db_session)

    response = client.get("/api/admin/fulfillment/orders", headers=ADMIN_HEADERS)

    assert response.status_code == 200
    orders = response.json()["orders"]
    assert orders[0]["order_id"] == order_id
    assert orders[0]["customer"]["email"] == "ada@example.test"
    assert orders[0]["property"]["address_line1"] == "Rua Teste 123"
    assert {item["device_type"]: item["quantity"] for item in orders[0]["line_items"]} == {
        "keyboard": 1,
        "magnetic": 2,
        "panel": 1,
    }


def test_admin_updates_fulfillment_status_with_audit_event(client, db_session) -> None:
    _, order_id = _paid_admin_order(client, db_session)

    response = client.patch(
        f"/api/admin/orders/{order_id}/fulfillment",
        headers=ADMIN_HEADERS,
        json={"fulfillment_status": "scheduled"},
    )

    assert response.status_code == 200
    assert response.json()["previous_fulfillment_status"] == "new"
    assert response.json()["fulfillment_status"] == "scheduled"
    db_session.expire_all()
    event = db_session.query(Event).filter(Event.event_name == "admin_fulfillment_status_updated").one()
    assert event.properties_json["order_id"] == order_id
    assert event.properties_json["fulfillment_status"] == "scheduled"


def test_admin_sees_failed_email_and_can_resend(client, db_session) -> None:
    _, order_id = _paid_admin_order(client, db_session, fail_email=True)

    detail = client.get(f"/api/admin/orders/{order_id}", headers=ADMIN_HEADERS)
    assert detail.status_code == 200
    assert detail.json()["email_status"] == "failed"
    assert "configured to fail" in detail.json()["email_attempts"][0]["error_message"]

    resend = client.post(
        f"/api/admin/orders/{order_id}/emails/order-confirmation",
        headers=ADMIN_HEADERS,
    )
    assert resend.status_code == 200
    assert resend.json()["status"] == "failed"
    db_session.expire_all()
    assert db_session.query(Email).count() == 2


def test_admin_can_filter_and_inspect_projects(client, db_session) -> None:
    project_id, _ = _priced_assisted_project(client, db_session)

    listing = client.get("/api/admin/projects?entry_context=assisted_sales", headers=ADMIN_HEADERS)
    assert listing.status_code == 200
    assert [row["project_id"] for row in listing.json()["projects"]] == [project_id]

    detail = client.get(f"/api/admin/projects/{project_id}", headers=ADMIN_HEADERS)
    assert detail.status_code == 200
    body = detail.json()
    assert body["customer"]["email"] == "ada@example.test"
    assert body["uploads"]
    assert body["planner_runs"]
    assert body["artifacts"]
    assert body["review"]["status"] == "approved"
    assert body["review"]["alarm_panel_location_json"] == [3, 4]
    assert body["review"]["electric_board_json"] == [3, 4]
    assert len(body["proposals"]) == 3
    assert body["checkout_sessions"] == []


def test_admin_checkout_link_reuses_checkout_tables(client, db_session) -> None:
    project_id, snapshot = _priced_assisted_project(client, db_session)

    checkout = _checkout_link(client, project_id, snapshot["kit_price_snapshot_id"])
    retry = _checkout_link(client, project_id, snapshot["kit_price_snapshot_id"])
    latest_retry = _checkout_link(client, project_id)

    assert checkout["project_id"] == project_id
    assert checkout["kit_price_snapshot_id"] == snapshot["kit_price_snapshot_id"]
    assert checkout["amount_cents"] == snapshot["total_cents"]
    assert retry["checkout_session_id"] == checkout["checkout_session_id"]
    assert latest_retry["checkout_session_id"] == checkout["checkout_session_id"]
    db_session.expire_all()
    snapshot_row = db_session.get(KitPriceSnapshot, UUID(snapshot["kit_price_snapshot_id"]))
    assert snapshot_row.status == "checkout_started"

    detail = client.get(f"/api/admin/projects/{project_id}", headers=ADMIN_HEADERS)
    assert detail.status_code == 200
    assert detail.json()["checkout_sessions"][0]["checkout_session_id"] == checkout["checkout_session_id"]


def test_sales_checkout_link_uses_sales_endpoint(client, db_session) -> None:
    project_id, snapshot = _priced_assisted_project(client, db_session)

    response = client.post(
        f"/api/sales/projects/{project_id}/checkout-link",
        headers=SALES_HEADERS,
        json={"kit_price_snapshot_id": snapshot["kit_price_snapshot_id"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["checkout"]["project_id"] == project_id
    assert body["checkout"]["kit_price_snapshot_id"] == snapshot["kit_price_snapshot_id"]
    assert body["delivery"] == {"mode": "link_only", "email_status": "not_sent"}
