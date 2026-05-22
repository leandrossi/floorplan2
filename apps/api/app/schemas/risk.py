from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class RiskResponse(BaseModel):
    status: str
    review_id: UUID
    artifact_id: UUID | None = None
    summary_text: str
    risk_overlay_url: str | None = None
    legend: list[dict[str, Any]] = Field(default_factory=list)
    details: list[str] = Field(default_factory=list)
