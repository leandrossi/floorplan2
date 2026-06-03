from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest

from app.adapters.email import LoggingEmailAdapter
from app.db.models.checkout import Email, Order
from app.db.models.pricing import KitPriceSnapshot
from app.db.seeds.catalog import seed_catalog
from app.deps import get_email_adapter
from app.main import app

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _processed_project(client) -> str:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    upload = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
    ).json()
    run = client.post(
        f"/api/projects/{project_id}/planner-runs",
        json={"floorplan_upload_id": upload["floorplan_upload_id"]},
    ).json()
    assert run["status"] == "succeeded"
    return project_id


def _ready_proposals(client, project_id: str) -> list[dict]:
    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 2],
            "electric_board_json": [3, 4],
            "struct_patch_json": [],
        },
    )
    assert saved.status_code == 200
    assert client.post(f"/api/projects/{project_id}/review/approve").status_code == 200
    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    generated = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert generated.status_code == 200
    return generated.json()["proposals"]


def _selected_recommended_proposal(client) -> tuple[str, dict]:
    project_id = _processed_project(client)
    proposals = _ready_proposals(client, project_id)
    recommended = next(card for card in proposals if card["security_level"] == "recommended")
    selected = client.post(
        f"/api/projects/{project_id}/proposal-selection",
        json={"proposal_id": recommended["proposal_id"]},
    )
    assert selected.status_code == 200
    return project_id, recommended


def _priced_snapshot(client, db_session) -> tuple[str, dict]:
    seed_catalog(db_session)
    db_session.commit()
    project_id, recommended = _selected_recommended_proposal(client)

    response = client.post(
        f"/api/projects/{project_id}/kit-price-snapshots",
        json={"proposal_id": recommended["proposal_id"]},
    )
    assert response.status_code == 200
    return project_id, response.json()


def _checkout_payload(project_id: str, snapshot_id: str) -> dict:
    return {
        "project_id": project_id,
        "kit_price_snapshot_id": snapshot_id,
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
    }


def _create_checkout(client, db_session) -> tuple[str, dict, dict]:
    project_id, snapshot = _priced_snapshot(client, db_session)
    payload = {
        **_checkout_payload(project_id, snapshot["kit_price_snapshot_id"]),
        "amount_cents": 1,
        "currency": "USD",
    }
    response = client.post("/api/checkout-sessions", json=payload)
    assert response.status_code == 200
    checkout = response.json()
    assert checkout["amount_cents"] == snapshot["total_cents"]
    assert checkout["currency"] == snapshot["currency"]
    return project_id, snapshot, checkout


def _signed_manual_payload(payload: dict) -> tuple[bytes, dict[str, str]]:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    signature = hmac.new(b"manual-test-secret", raw, hashlib.sha256).hexdigest()
    return raw, {"x-manual-signature": signature, "content-type": "application/json"}


def _webhook_payload(checkout: dict, *, status: str = "paid", event_id: str = "evt_paid", amount_delta: int = 0) -> dict:
    return {
        "event_id": event_id,
        "event_type": f"payment.{status}",
        "provider_session_id": checkout["provider_session_id"],
        "payment_reference": f"pay_{event_id}",
        "status": status,
        "amount_cents": checkout["amount_cents"] + amount_delta,
        "currency": checkout["currency"],
        "occurred_at": datetime.now(timezone.utc).isoformat(),
    }


def test_checkout_session_uses_backend_snapshot_total(client, db_session) -> None:
    project_id, snapshot, checkout = _create_checkout(client, db_session)

    assert checkout["project_id"] == project_id
    assert checkout["kit_price_snapshot_id"] == snapshot["kit_price_snapshot_id"]
    assert checkout["provider"] == "manual"
    assert checkout["status"] == "created"
    assert checkout["checkout_url"].startswith("manual://checkout/")


def test_checkout_session_reuses_started_snapshot(client, db_session) -> None:
    project_id, snapshot, checkout = _create_checkout(client, db_session)

    retry = client.post(
        "/api/checkout-sessions",
        json=_checkout_payload(project_id, snapshot["kit_price_snapshot_id"]),
    )

    assert retry.status_code == 200
    assert retry.json()["checkout_session_id"] == checkout["checkout_session_id"]
    assert retry.json()["checkout_url"] == checkout["checkout_url"]


def test_checkout_blocks_expired_price_snapshot(client, db_session) -> None:
    project_id, snapshot = _priced_snapshot(client, db_session)
    row = db_session.get(KitPriceSnapshot, UUID(snapshot["kit_price_snapshot_id"]))
    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    response = client.post(
        "/api/checkout-sessions",
        json=_checkout_payload(project_id, snapshot["kit_price_snapshot_id"]),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Price snapshot expired."


def test_verified_paid_webhook_creates_one_order_and_confirmation_email(client, db_session) -> None:
    _, _, checkout = _create_checkout(client, db_session)

    status_before = client.get(f"/api/checkout-sessions/{checkout['checkout_session_id']}")
    assert status_before.status_code == 200
    assert status_before.json()["order_id"] is None

    raw, headers = _signed_manual_payload(_webhook_payload(checkout))
    paid = client.post("/api/webhooks/payments/manual", content=raw, headers=headers)
    assert paid.status_code == 200
    order_id = paid.json()["order_id"]
    assert paid.json()["status"] == "paid"
    assert order_id is not None

    duplicate_raw, duplicate_headers = _signed_manual_payload(
        _webhook_payload(checkout, event_id="evt_paid_duplicate")
    )
    duplicate = client.post("/api/webhooks/payments/manual", content=duplicate_raw, headers=duplicate_headers)
    assert duplicate.status_code == 200
    assert duplicate.json()["order_id"] == order_id

    db_session.expire_all()
    assert db_session.query(Order).count() == 1
    assert db_session.query(Email).count() == 1

    order = client.get(f"/api/orders/{order_id}")
    assert order.status_code == 200
    body = order.json()
    assert body["order_number"].startswith("ORD-")
    assert body["payment_status"] == "paid"
    assert body["fulfillment_status"] == "new"
    assert body["total_cents"] == checkout["amount_cents"]
    assert body["currency"] == checkout["currency"]
    assert body["email_status"] == "sent"
    assert body["line_items"]

    emails = client.get(f"/api/orders/{order_id}/emails")
    assert emails.status_code == 200
    assert len(emails.json()) == 1
    assert emails.json()[0]["status"] == "sent"


def test_invalid_payment_webhook_signature_is_rejected(client, db_session) -> None:
    _, _, checkout = _create_checkout(client, db_session)
    raw = json.dumps(_webhook_payload(checkout)).encode("utf-8")

    response = client.post(
        "/api/webhooks/payments/manual",
        content=raw,
        headers={"x-manual-signature": "bad", "content-type": "application/json"},
    )

    assert response.status_code == 400
    db_session.expire_all()
    assert db_session.query(Order).count() == 0


def test_paid_webhook_amount_mismatch_creates_no_order(client, db_session) -> None:
    _, _, checkout = _create_checkout(client, db_session)

    raw, headers = _signed_manual_payload(_webhook_payload(checkout, amount_delta=1))
    response = client.post("/api/webhooks/payments/manual", content=raw, headers=headers)

    assert response.status_code == 200
    assert response.json()["order_id"] is None
    assert response.json()["status"] == "failed"
    db_session.expire_all()
    assert db_session.query(Order).count() == 0

    status = client.get(f"/api/checkout-sessions/{checkout['checkout_session_id']}").json()
    assert status["status"] == "failed"
    assert "amount or currency" in status["failure_reason"]


@pytest.mark.parametrize("payment_status", ["failed", "cancelled", "expired"])
def test_non_paid_payment_webhooks_create_no_order(client, db_session, payment_status: str) -> None:
    _, _, checkout = _create_checkout(client, db_session)

    raw, headers = _signed_manual_payload(
        _webhook_payload(checkout, status=payment_status, event_id=f"evt_{payment_status}")
    )
    response = client.post("/api/webhooks/payments/manual", content=raw, headers=headers)

    assert response.status_code == 200
    assert response.json()["status"] == payment_status
    assert response.json()["order_id"] is None
    db_session.expire_all()
    assert db_session.query(Order).count() == 0


def test_email_failure_is_persisted_without_rolling_back_paid_order(client, db_session) -> None:
    app.dependency_overrides[get_email_adapter] = lambda: LoggingEmailAdapter(fail_sends=True)
    _, _, checkout = _create_checkout(client, db_session)

    raw, headers = _signed_manual_payload(_webhook_payload(checkout))
    paid = client.post("/api/webhooks/payments/manual", content=raw, headers=headers)

    assert paid.status_code == 200
    order_id = paid.json()["order_id"]
    assert order_id is not None
    db_session.expire_all()
    assert db_session.query(Order).count() == 1
    email = db_session.query(Email).one()
    assert email.status == "failed"
    assert "configured to fail" in email.error_message

    order = client.get(f"/api/orders/{order_id}")
    assert order.status_code == 200
    assert order.json()["email_status"] == "failed"

    resend = client.post(f"/api/orders/{order_id}/emails/order-confirmation")
    assert resend.status_code == 200
    assert resend.json()["status"] == "failed"
    db_session.expire_all()
    assert db_session.query(Email).count() == 2
