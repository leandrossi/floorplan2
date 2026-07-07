from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class ProjectCreateRequest(BaseModel):
    entry_context: str = Field(default="self_serve")
    customer_id: UUID | None = None
    property_id: UUID | None = None


class QualificationUpdateRequest(BaseModel):
    property_type: str | None = None
    occupancy_type: str | None = None
    objective: str | None = None
    city_area: str | None = None


class QualificationResponse(BaseModel):
    property_type: str | None = None
    occupancy_type: str | None = None
    objective: str | None = None
    city_area: str | None = None


class UploadSummary(BaseModel):
    floorplan_upload_id: UUID
    validation_status: str
    original_filename: str
    file_size_bytes: int
    mime_type: str | None = None
    source_url: str | None = None
    preview_url: str | None = None


class PlannerRunSummary(BaseModel):
    planner_run_id: UUID
    status: str
    phase: str | None = None
    progress: float | None = None
    pipeline_version: str | None = None
    error_code: str | None = None
    error_message: str | None = None


class ArtifactSummary(BaseModel):
    artifact_id: UUID
    kind: str
    url: str
    mime_type: str | None = None


class ProjectFloorResponse(BaseModel):
    floor_id: UUID
    floor_index: int
    label: str
    source_type: str | None = None
    status: str
    is_main_floor: bool
    template_id: str | None = None
    active_upload: UploadSummary | None = None
    latest_planner_run: PlannerRunSummary | None = None
    review_id: UUID | None = None


class ProjectResponse(BaseModel):
    project_id: UUID
    status: str
    current_step: str | None = None
    entry_context: str
    selected_proposal_id: UUID | None = None
    selected_security_level: str | None = None
    qualification: QualificationResponse | None = None
    floor_count: int = 1
    global_source_type: str | None = None
    main_floor_index: int = 0
    floors: list[ProjectFloorResponse] = Field(default_factory=list)
    active_floor_id: UUID | None = None
    active_upload: UploadSummary | None = None
    latest_planner_run: PlannerRunSummary | None = None
    available_artifacts: list[ArtifactSummary] = Field(default_factory=list)
