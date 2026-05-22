from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone

from app.adapters.payment.base import (
    CheckoutSessionRequest,
    CheckoutSessionResult,
    PaymentWebhookVerificationError,
    VerifiedPaymentEvent,
)


class ManualPaymentAdapter:
    def __init__(self, *, webhook_secret: str, checkout_base_url: str = "manual://checkout") -> None:
        self._webhook_secret = webhook_secret
        self._checkout_base_url = checkout_base_url.rstrip("/")

    def get_provider_name(self) -> str:
        return "manual"

    def create_checkout_session(self, request: CheckoutSessionRequest) -> CheckoutSessionResult:
        provider_session_id = f"manual_{request.checkout_session_id}"
        return CheckoutSessionResult(
            provider=self.get_provider_name(),
            provider_session_id=provider_session_id,
            checkout_url=f"{self._checkout_base_url}/{provider_session_id}",
            amount_cents=request.amount_cents,
            currency=request.currency,
            expires_at=request.expires_at,
            raw_metadata={"project_id": request.project_id, **request.metadata},
        )

    def verify_webhook(self, headers: dict[str, str], raw_body: bytes) -> VerifiedPaymentEvent:
        signature = headers.get("x-manual-signature")
        expected = hmac.new(
            self._webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        if not signature or not hmac.compare_digest(signature, expected):
            raise PaymentWebhookVerificationError("Invalid manual payment webhook signature.")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
            occurred_at = payload.get("occurred_at")
            if occurred_at:
                parsed_occurred_at = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
            else:
                parsed_occurred_at = datetime.now(timezone.utc)

            return VerifiedPaymentEvent(
                provider=self.get_provider_name(),
                event_id=str(payload["event_id"]),
                event_type=str(payload.get("event_type", "payment.updated")),
                provider_session_id=str(payload["provider_session_id"]),
                payment_reference=str(payload.get("payment_reference") or payload["event_id"]),
                status=str(payload["status"]),
                amount_cents=int(payload["amount_cents"]),
                currency=str(payload["currency"]).upper(),
                occurred_at=parsed_occurred_at,
                raw_payload=payload,
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise PaymentWebhookVerificationError("Invalid manual payment webhook payload.") from exc
