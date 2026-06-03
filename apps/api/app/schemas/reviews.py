from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ReviewValidationSummary(BaseModel):
    blocking_errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checklist: list[dict[str, Any]] = Field(default_factory=list)
    error_cells: list[list[int]] = Field(default_factory=list)
    warning_short_cells: list[list[int]] = Field(default_factory=list)
    warning_long_cells: list[list[int]] = Field(default_factory=list)
    approval_allowed: bool = False


class ReviewUpdateRequest(BaseModel):
    main_entry_json: list[int] | None = None
    electric_board_json: list[int] | None = None
    struct_patch_json: list[dict[str, int]] = Field(default_factory=list)


class ReviewArtifactRefs(BaseModel):
    review_bundle_artifact_id: UUID | None = None
    review_bundle_url: str | None = None
    review_preview_url: str | None = None
    approved_artifact_id: UUID | None = None
    corrected_preview_url: str | None = None


class ReviewResponse(BaseModel):
    review_id: UUID | None = None
    project_id: UUID
    planner_run_id: UUID | None = None
    status: str
    main_entry_json: list[int] | None = None
    electric_board_json: list[int] | None = None
    struct_patch_json: list[dict[str, int]] = Field(default_factory=list)
    validation: ReviewValidationSummary
    artifacts: ReviewArtifactRefs
    approved_at: datetime | None = None
