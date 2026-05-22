from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class OrderLineItemResponse(BaseModel):
    sku: str
    name: str
    device_type: str
    purpose: str | None = None
    quantity: int
    unit_price_cents: int
    subtotal_cents: int


class OrderCustomerResponse(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None


class OrderPropertyResponse(BaseModel):
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    region: str | None = None
    postal_code: str | None = None
    country: str | None = None


class OrderResponse(BaseModel):
    order_id: UUID
    order_number: str
    project_id: UUID
    checkout_session_id: UUID
    payment_status: str
    fulfillment_status: str
    selected_security_level: str
    line_items: list[OrderLineItemResponse] = Field(default_factory=list)
    total_cents: int
    currency: str
    email_status: str
    customer: OrderCustomerResponse
    property: OrderPropertyResponse
    paid_at: datetime


class EmailResponse(BaseModel):
    email_id: UUID
    order_id: UUID | None = None
    kind: str
    recipient_email: str
    subject: str
    provider: str
    provider_message_id: str | None = None
    status: str
    error_message: str | None = None
    sent_at: datetime | None = None
    created_at: datetime
