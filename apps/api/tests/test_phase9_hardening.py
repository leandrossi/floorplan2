from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone
from uuid import UUID

import httpx
import pytest

from app.adapters.email.smtp import SmtpEmailAdapter
from app.adapters.payment.stripe import StripePaymentAdapter
from app.config import RuntimeConfigError, Settings
from app.db.models.artifact import Artifact

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_production_like_environment_rejects_dev_adapters_and_tokens() -> None:
    settings = Settings(APP_ENV="production")

    with pytest.raises(RuntimeConfigError) as exc:
        settings.validate_runtime()

    message = str(exc.value)
    assert "STORAGE_PROVIDER=s3" in message
    assert "real payment provider" in message
    assert "real email provider" in message
    assert "ADMIN_API_TOKEN" in message
    assert "ARTIFACT_ACCESS_SECRET" in message


def test_staging_runtime_accepts_real_provider_configuration() -> None:
    settings = Settings(
        APP_ENV="staging",
        STORAGE_PROVIDER="s3",
        S3_BUCKET="floorplan-staging",
        S3_ACCESS_KEY_ID="access",
        S3_SECRET_ACCESS_KEY="secret",
        PAYMENT_PROVIDER="stripe",
        STRIPE_SECRET_KEY="sk_test_123",
        STRIPE_WEBHOOK_SECRET="whsec_123",
        EMAIL_PROVIDER="smtp",
        SMTP_HOST="smtp.example.test",
        SMTP_USERNAME="user",
        SMTP_PASSWORD="password",
        ADMIN_API_TOKEN="a" * 32,
        ARTIFACT_ACCESS_SECRET="b" * 32,
    )

    settings.validate_runtime()


def test_artifact_access_uses_signed_api_proxy(client, db_session) -> None:
    project_id = client.post("/api/projects", json={}).json()["project_id"]
    upload = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
    )
    assert upload.status_code == 200

    artifact = (
        db_session.query(Artifact)
        .filter(Artifact.project_id == UUID(project_id), Artifact.kind == "upload")
        .one()
    )
    project = client.get(f"/api/projects/{project_id}").json()
    artifact_url = next(row["url"] for row in project["available_artifacts"] if row["artifact_id"] == str(artifact.id))
    assert artifact_url.startswith(f"/api/artifacts/{artifact.id}/content?token=")

    forbidden = client.get(f"/api/artifacts/{artifact.id}/content?token=bad")
    assert forbidden.status_code == 403

    response = client.get(artifact_url)
    assert response.status_code == 200
    assert response.content == PNG_BYTES


def test_request_logging_adds_request_id_header(client) -> None:
    response = client.get("/health", headers={"X-Request-ID": "req-phase9"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-phase9"


def test_stripe_adapter_creates_checkout_and_verifies_webhook() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/checkout/sessions"
        assert request.headers["authorization"].startswith("Basic ")
        return httpx.Response(
            200,
            json={
                "id": "cs_test_123",
                "url": "https://checkout.stripe.test/session",
                "amount_total": 34600,
                "currency": "eur",
            },
        )

    adapter = StripePaymentAdapter(
        secret_key="sk_test_123",
        webhook_secret="whsec_test",
        success_url="https://web.test/success",
        cancel_url="https://web.test/cancel",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    checkout = adapter.create_checkout_session(
        request=httpx_checkout_request(),
    )
    assert checkout.provider == "stripe"
    assert checkout.provider_session_id == "cs_test_123"
    assert checkout.checkout_url == "https://checkout.stripe.test/session"

    raw, headers = signed_stripe_payload(
        {
            "id": "evt_123",
            "type": "checkout.session.completed",
            "created": int(time.time()),
            "data": {
                "object": {
                    "id": "cs_test_123",
                    "payment_status": "paid",
                    "amount_total": 34600,
                    "currency": "eur",
                    "payment_intent": "pi_123",
                }
            },
        },
        "whsec_test",
    )
    event = adapter.verify_webhook(headers, raw)
    assert event.status == "paid"
    assert event.provider_session_id == "cs_test_123"
    assert event.payment_reference == "pi_123"


def test_smtp_adapter_persists_failed_send_status(monkeypatch) -> None:
    class FailingSmtp:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            pass

        def starttls(self) -> None:
            pass

        def login(self, username: str, password: str) -> None:
            pass

        def send_message(self, message) -> None:
            raise RuntimeError("smtp down")

    monkeypatch.setattr("smtplib.SMTP", FailingSmtp)
    adapter = SmtpEmailAdapter(
        host="smtp.example.test",
        port=587,
        username="user",
        password="password",
        from_address="orders@example.test",
    )

    result = adapter.send_email(
        message=type(
            "Message",
            (),
            {
                "to": "ada@example.test",
                "subject": "Order confirmed",
                "template_key": "order_confirmation",
                "template_data": {"order_number": "ORD-1"},
                "reply_to": None,
            },
        )()
    )

    assert result.provider == "smtp"
    assert result.status == "failed"
    assert "smtp down" in result.error_message


def httpx_checkout_request():
    from app.adapters.payment.base import CheckoutSessionRequest

    return CheckoutSessionRequest(
        checkout_session_id="checkout-1",
        project_id="project-1",
        kit_price_snapshot_id="snapshot-1",
        customer_email="ada@example.test",
        amount_cents=34600,
        currency="EUR",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )


def signed_stripe_payload(payload: dict, secret: str) -> tuple[bytes, dict[str, str]]:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    timestamp = int(time.time())
    signature = hmac.new(secret.encode("utf-8"), f"{timestamp}.{raw.decode('utf-8')}".encode("utf-8"), hashlib.sha256).hexdigest()
    return raw, {"stripe-signature": f"t={timestamp},v1={signature}"}
