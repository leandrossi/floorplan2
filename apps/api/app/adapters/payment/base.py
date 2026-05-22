from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class CheckoutSessionRequest:
    checkout_session_id: str
    project_id: str
    kit_price_snapshot_id: str
    customer_email: str
    amount_cents: int
    currency: str
    expires_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CheckoutSessionResult:
    provider: str
    provider_session_id: str
    checkout_url: str
    amount_cents: int
    currency: str
    expires_at: datetime
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class VerifiedPaymentEvent:
    provider: str
    event_id: str
    event_type: str
    provider_session_id: str
    payment_reference: str
    status: str
    amount_cents: int
    currency: str
    occurred_at: datetime
    raw_payload: dict[str, Any] = field(default_factory=dict)


class PaymentWebhookVerificationError(Exception):
    pass


class PaymentAdapter(Protocol):
    def get_provider_name(self) -> str:
        raise NotImplementedError

    def create_checkout_session(self, request: CheckoutSessionRequest) -> CheckoutSessionResult:
        raise NotImplementedError

    def verify_webhook(self, headers: dict[str, str], raw_body: bytes) -> VerifiedPaymentEvent:
        raise NotImplementedError
