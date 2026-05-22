from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.projects import ArtifactSummary


class PlannerRunCreateRequest(BaseModel):
    floorplan_upload_id: UUID


class PlannerRunResponse(BaseModel):
    planner_run_id: UUID
    project_id: UUID
    status: str
    phase: str | None = None
    progress: float | None = None
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    artifacts: list[ArtifactSummary] = Field(default_factory=list)
