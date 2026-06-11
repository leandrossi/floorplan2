from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.db.models.floorplan_upload import FloorplanUpload
from app.db.models.planner_run import PlannerRun
from app.db.models.projects import Project
from app.db.models.properties import Property
from app.schemas.projects import (
    ArtifactSummary,
    PlannerRunSummary,
    ProjectResponse,
    QualificationResponse,
    UploadSummary,
)
from app.schemas.planner_runs import PlannerRunResponse
from app.services.artifact_service import ArtifactService
from app.services.planner_errors import public_planner_error_message


def qualification_from_property(prop: Property | None) -> QualificationResponse | None:
    if prop is None:
        return None
    return QualificationResponse(
        property_type=prop.property_type,
        occupancy_type=prop.occupancy_type,
        objective=prop.objective,
        city_area=prop.city_area,
    )


def upload_summary(upload: FloorplanUpload, artifacts: ArtifactService) -> UploadSummary:
    preview_url = (
        artifacts.url_for_key(upload.preview_storage_uri) if upload.preview_storage_uri else None
    )
    return UploadSummary(
        floorplan_upload_id=upload.id,
        validation_status=upload.validation_status,
        original_filename=upload.original_filename,
        file_size_bytes=upload.file_size_bytes,
        preview_url=preview_url,
    )


def planner_run_summary(run: PlannerRun) -> PlannerRunSummary:
    return PlannerRunSummary(
        planner_run_id=run.id,
        status=run.status,
        phase=run.phase,
        progress=run.progress,
        pipeline_version=run.pipeline_version,
        error_code=run.error_code,
        error_message=public_planner_error_message(run.error_code, run.error_message),
    )


def artifact_summaries(rows: list[Artifact], artifacts: ArtifactService) -> list[ArtifactSummary]:
    return [
        ArtifactSummary(
            artifact_id=row.id,
            kind=row.kind,
            url=artifacts.public_url(row),
            mime_type=row.mime_type,
        )
        for row in rows
    ]


def build_project_response(
    db: Session,
    project: Project,
    *,
    artifacts: ArtifactService,
    prop: Property | None = None,
    active_upload: FloorplanUpload | None = None,
    latest_run: PlannerRun | None = None,
    artifact_rows: list[Artifact] | None = None,
) -> ProjectResponse:
    if prop is None and project.property_id:
        prop = db.get(Property, project.property_id)

    upload_out = None
    if active_upload is not None:
        upload_out = upload_summary(active_upload, artifacts)

    run_out = planner_run_summary(latest_run) if latest_run else None
    rows = artifact_rows if artifact_rows is not None else artifacts.list_for_project(db, project.id)

    return ProjectResponse(
        project_id=project.id,
        status=project.status,
        current_step=project.current_step,
        entry_context=project.entry_context,
        selected_proposal_id=project.selected_proposal_id,
        selected_security_level=project.selected_security_level,
        qualification=qualification_from_property(prop),
        active_upload=upload_out,
        latest_planner_run=run_out,
        available_artifacts=artifact_summaries(rows, artifacts),
    )


def build_planner_run_response(run: PlannerRun, artifact_rows: list[Artifact], artifacts: ArtifactService) -> PlannerRunResponse:
    return PlannerRunResponse(
        planner_run_id=run.id,
        project_id=run.project_id,
        status=run.status,
        phase=run.phase,
        progress=run.progress,
        error_code=run.error_code,
        error_message=public_planner_error_message(run.error_code, run.error_message),
        started_at=run.started_at,
        finished_at=run.finished_at,
        artifacts=artifact_summaries(artifact_rows, artifacts),
    )
