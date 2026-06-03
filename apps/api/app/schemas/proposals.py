from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class ProposalGenerateRequest(BaseModel):
    security_levels: list[str] | None = None


class ProposalCard(BaseModel):
    proposal_id: UUID
    security_level: str
    label: str
    status: str
    summary_text: str | None = None
    positioning_text: str | None = None
    simple_explanation: str | None = None
    device_counts: dict[str, int] = Field(default_factory=dict)
    devices: list[dict[str, object]] = Field(default_factory=list)
    total_devices: int
    grid_h: int = 0
    grid_w: int = 0
    overlay_url: str | None = None
    is_recommended: bool = False
    is_selected: bool = False


class ProposalListResponse(BaseModel):
    project_id: UUID
    proposals: list[ProposalCard] = Field(default_factory=list)


class ProposalSelectionRequest(BaseModel):
    proposal_id: UUID


class ProposalSelectionResponse(BaseModel):
    project_id: UUID
    selected_proposal_id: UUID
    selected_security_level: str
