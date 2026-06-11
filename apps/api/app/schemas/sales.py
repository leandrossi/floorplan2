from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.checkout import CheckoutSessionResponse


class SalesCheckoutDeliveryResponse(BaseModel):
    mode: Literal["link_only"] = "link_only"
    email_status: Literal["not_sent"] = "not_sent"


class SalesCheckoutLinkResponse(BaseModel):
    checkout: CheckoutSessionResponse
    delivery: SalesCheckoutDeliveryResponse = Field(default_factory=SalesCheckoutDeliveryResponse)
