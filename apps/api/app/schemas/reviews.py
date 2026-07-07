from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ReviewValidationSummary(BaseModel):
    blocking_errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checklist: list[dict[str, Any]] = Field(default_factory=list)
    field_errors: dict[str, list[str]] = Field(default_factory=dict)
    error_cells: list[list[int]] = Field(default_factory=list)
    warning_short_cells: list[list[int]] = Field(default_factory=list)
    warning_long_cells: list[list[int]] = Field(default_factory=list)
    approval_allowed: bool = False


class ReviewUpdateRequest(BaseModel):
    main_entry_json: list[int] | None = None
    alarm_panel_location_json: list[int] | None = None
    electric_board_json: list[int] | None = None
    alarm_panel_criteria_json: dict[str, Any] | None = None
    room_names_json: list[dict[str, Any]] | None = None
    current_step: str | None = Field(default=None, max_length=64)
    struct_patch_json: list[dict[str, int]] = Field(default_factory=list)


class ReviewArtifactRefs(BaseModel):
    review_bundle_artifact_id: UUID | None = None
    review_bundle_url: str | None = None
    review_preview_url: str | None = None
    approved_artifact_id: UUID | None = None
    corrected_preview_url: str | None = None


class RoomCandidate(BaseModel):
    room_key: str
    source: str
    raw_id: int
    required: bool = True
    name: str | None = None


class ReviewResponse(BaseModel):
    review_id: UUID | None = None
    project_id: UUID
    floor_id: UUID | None = None
    planner_run_id: UUID | None = None
    floorplan_source: str = "detected"
    status: str
    main_entry_json: list[int] | None = None
    alarm_panel_location_json: list[int] | None = None
    electric_board_json: list[int] | None = None
    alarm_panel_criteria_json: dict[str, Any] | None = None
    room_candidates: list[RoomCandidate] = Field(default_factory=list)
    room_names_json: list[dict[str, Any]] | None = None
    struct_patch_json: list[dict[str, int]] = Field(default_factory=list)
    validation: ReviewValidationSummary
    artifacts: ReviewArtifactRefs
    approved_at: datetime | None = None
