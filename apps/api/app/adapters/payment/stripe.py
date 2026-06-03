from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.adapters.payment.base import (
    CheckoutSessionRequest,
    CheckoutSessionResult,
    PaymentWebhookVerificationError,
    VerifiedPaymentEvent,
)


class StripePaymentAdapter:
    def __init__(
        self,
        *,
        secret_key: str,
        webhook_secret: str,
        success_url: str,
        cancel_url: str,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._secret_key = secret_key
        self._webhook_secret = webhook_secret
        self._success_url = success_url
        self._cancel_url = cancel_url
        self._http = http_client or httpx.Client(timeout=20)

    def get_provider_name(self) -> str:
        return "stripe"

    def create_checkout_session(self, request: CheckoutSessionRequest) -> CheckoutSessionResult:
        response = self._http.post(
            "https://api.stripe.com/v1/checkout/sessions",
            auth=(self._secret_key, ""),
            data={
                "mode": "payment",
                "client_reference_id": request.checkout_session_id,
                "customer_email": request.customer_email,
                "success_url": self._success_url,
                "cancel_url": self._cancel_url,
                "line_items[0][quantity]": "1",
                "line_items[0][price_data][currency]": request.currency.lower(),
                "line_items[0][price_data][unit_amount]": str(request.amount_cents),
                "line_items[0][price_data][product_data][name]": "Personalized security kit",
                "metadata[project_id]": request.project_id,
                "metadata[checkout_session_id]": request.checkout_session_id,
                "metadata[kit_price_snapshot_id]": request.kit_price_snapshot_id,
            },
        )
        response.raise_for_status()
        payload = response.json()
        provider_session_id = str(payload["id"])
        return CheckoutSessionResult(
            provider=self.get_provider_name(),
            provider_session_id=provider_session_id,
            checkout_url=str(payload["url"]),
            amount_cents=int(payload.get("amount_total") or request.amount_cents),
            currency=str(payload.get("currency") or request.currency).upper(),
            expires_at=request.expires_at,
            raw_metadata=payload,
        )

    def verify_webhook(self, headers: dict[str, str], raw_body: bytes) -> VerifiedPaymentEvent:
        signature_header = headers.get("stripe-signature")
        if not signature_header:
            raise PaymentWebhookVerificationError("Missing Stripe signature.")
        timestamp, signatures = self._parse_signature_header(signature_header)
        if abs(time.time() - timestamp) > 300:
            raise PaymentWebhookVerificationError("Expired Stripe webhook signature.")
        signed_payload = f"{int(timestamp)}.{raw_body.decode('utf-8')}".encode("utf-8")
        expected = hmac.new(self._webhook_secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
        if not any(hmac.compare_digest(expected, candidate) for candidate in signatures):
            raise PaymentWebhookVerificationError("Invalid Stripe webhook signature.")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
            event_type = str(payload["type"])
            obj = payload["data"]["object"]
            return self._event_from_checkout_session(payload, event_type, obj)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise PaymentWebhookVerificationError("Invalid Stripe webhook payload.") from exc

    def _event_from_checkout_session(
        self,
        payload: dict[str, Any],
        event_type: str,
        obj: dict[str, Any],
    ) -> VerifiedPaymentEvent:
        if event_type == "checkout.session.completed" and obj.get("payment_status") == "paid":
            status = "paid"
        elif event_type == "checkout.session.expired":
            status = "expired"
        elif event_type == "checkout.session.async_payment_failed":
            status = "failed"
        else:
            status = str(obj.get("payment_status") or "pending")

        created = payload.get("created") or obj.get("created")
        occurred_at = datetime.fromtimestamp(int(created), timezone.utc) if created else datetime.now(timezone.utc)
        return VerifiedPaymentEvent(
            provider=self.get_provider_name(),
            event_id=str(payload["id"]),
            event_type=event_type,
            provider_session_id=str(obj["id"]),
            payment_reference=str(obj.get("payment_intent") or obj["id"]),
            status=status,
            amount_cents=int(obj.get("amount_total") or 0),
            currency=str(obj.get("currency") or "").upper(),
            occurred_at=occurred_at,
            raw_payload=payload,
        )

    def _parse_signature_header(self, value: str) -> tuple[float, list[str]]:
        timestamp: float | None = None
        signatures: list[str] = []
        for item in value.split(","):
            key, _, part_value = item.partition("=")
            if key == "t":
                timestamp = float(part_value)
            elif key == "v1":
                signatures.append(part_value)
        if timestamp is None or not signatures:
            raise PaymentWebhookVerificationError("Malformed Stripe signature.")
        return timestamp, signatures
