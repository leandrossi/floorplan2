from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.projects import ProjectFloorResponse, PlannerRunSummary, UploadSummary


class FloorsSetupRequest(BaseModel):
    floor_count: int = Field(ge=1, le=3)
    main_floor_index: int = Field(default=0, ge=0, le=2)


class GlobalSourceRequest(BaseModel):
    source_type: str


class TemplateSelectRequest(BaseModel):
    template_id: str


class FloorsSetupResponse(BaseModel):
    floor_count: int
    global_source_type: str | None = None
    main_floor_index: int
    floors: list[ProjectFloorResponse]


class TemplateCandidateResponse(BaseModel):
    template_id: str
    label: str
    environment_counts: dict[str, int]
    match_quality: str
    match_explanation: str
    rank: int
    preview_url: str | None = None
    variant_index: int | None = None
    rooms_metadata: dict[str, dict[str, str]] | None = None


class TemplateSearchResponse(BaseModel):
    candidates: list[TemplateCandidateResponse]
    variants_expected: int = 5
    variants_returned: int = 0
    coverage_status: str = "full"
