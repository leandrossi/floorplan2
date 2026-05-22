from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class KitPriceSnapshotCreateRequest(BaseModel):
    proposal_id: UUID
    currency: str | None = None


class KitLineItemResponse(BaseModel):
    sku: str
    name: str
    device_type: str
    purpose: str | None = None
    quantity: int
    unit_price_cents: int
    subtotal_cents: int


class KitPriceSnapshotResponse(BaseModel):
    kit_price_snapshot_id: UUID
    project_id: UUID
    proposal_id: UUID
    status: str
    selected_security_level: str
    package_label: str
    line_items: list[KitLineItemResponse] = Field(default_factory=list)
    subtotal_cents: int
    tax_cents: int
    discount_cents: int
    total_cents: int
    currency: str
    expires_at: datetime
    checkout_available: bool
    blocking_reason: str | None = None
