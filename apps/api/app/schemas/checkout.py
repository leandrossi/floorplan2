from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CheckoutCustomerInput(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=320)
    phone: str | None = Field(default=None, max_length=64)


class CheckoutPropertyInput(BaseModel):
    address_line1: str = Field(min_length=1, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=128)
    region: str | None = Field(default=None, max_length=128)
    postal_code: str | None = Field(default=None, max_length=32)
    country: str | None = Field(default=None, max_length=64)


class CheckoutSessionCreateRequest(BaseModel):
    project_id: UUID
    kit_price_snapshot_id: UUID
    customer: CheckoutCustomerInput
    property: CheckoutPropertyInput
    amount_cents: int | None = None
    currency: str | None = None


class CheckoutSessionResponse(BaseModel):
    checkout_session_id: UUID
    project_id: UUID
    kit_price_snapshot_id: UUID
    provider: str
    provider_session_id: str
    checkout_url: str
    status: str
    amount_cents: int
    currency: str
    expires_at: datetime


class PaymentWebhookResponse(BaseModel):
    accepted: bool
    checkout_session_id: UUID | None = None
    status: str
    order_id: UUID | None = None


class CheckoutStatusResponse(BaseModel):
    checkout_session_id: UUID
    project_id: UUID
    kit_price_snapshot_id: UUID
    status: str
    amount_cents: int
    currency: str
    provider: str
    order_id: UUID | None = None
    failure_reason: str | None = None
