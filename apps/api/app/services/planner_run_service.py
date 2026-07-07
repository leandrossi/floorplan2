from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.adapters.storage.local import LocalStorageAdapter
from app.config import get_settings
from app.db.models.floorplan_upload import FloorplanUpload
from app.db.models.planner_run import PlannerRun
from app.services.artifact_service import ArtifactService
from app.services.planner_errors import classify_processing_error, public_planner_error_message
from app.services.planner_orchestrator import PlannerOrchestrator, PlannerRunOutcome
from app.services.project_service import ProjectService

logger = logging.getLogger(__name__)


class PlannerRunNotFoundError(Exception):
    pass


class InvalidUploadForRunError(Exception):
    pass


class PlannerRunService:
    def __init__(
        self,
        orchestrator: PlannerOrchestrator | None = None,
        project_service: ProjectService | None = None,
        artifact_service: ArtifactService | None = None,
    ) -> None:
        self._orchestrator = orchestrator or PlannerOrchestrator()
        self._projects = project_service or ProjectService()
        self._artifact_service = artifact_service

    def _artifacts(self, storage) -> ArtifactService:
        if self._artifact_service is not None:
            return self._artifact_service
        return ArtifactService(storage)

    def get(self, db: Session, planner_run_id: uuid.UUID) -> PlannerRun:
        run = db.get(PlannerRun, planner_run_id)
        if run is None:
            raise PlannerRunNotFoundError(str(planner_run_id))
        return run

    def _resolve_upload_path(self, storage, upload: FloorplanUpload) -> Path:
        if isinstance(storage, LocalStorageAdapter):
            return storage._path_for(upload.storage_uri)
        raise InvalidUploadForRunError("Unsupported storage adapter for upload resolution.")

    def create_and_execute(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floorplan_upload_id: uuid.UUID,
        storage,
        project_floor_id: uuid.UUID | None = None,
        update_project_status: bool = True,
    ) -> PlannerRun:
        project = self._projects.get(db, project_id)
        upload = db.get(FloorplanUpload, floorplan_upload_id)
        if upload is None or upload.project_id != project_id:
            raise InvalidUploadForRunError("Upload not found for project.")
        if upload.validation_status != "valid" or not upload.storage_uri:
            raise InvalidUploadForRunError("Upload is not valid for processing.")

        settings = get_settings()
        run = PlannerRun(
            project_id=project_id,
            project_floor_id=project_floor_id,
            floorplan_upload_id=floorplan_upload_id,
            status="queued",
            phase="queued",
            progress=0.0,
            pipeline_version=settings.pipeline_version,
            planner_version=settings.planner_version,
        )
        db.add(run)
        db.flush()

        workspace = self._orchestrator.workspace_for_project(project_id, run.id)
        run.workspace_prefix = workspace.root
        run.status = "running"
        run.phase = "reading_floorplan"
        run.progress = 0.1
        run.started_at = datetime.now(timezone.utc)
        if update_project_status:
            self._projects.set_status(db, project, "processing", current_step="processing")
        db.flush()

        artifacts = self._artifacts(storage)
        started = time.perf_counter()
        upload_path = self._resolve_upload_path(storage, upload)

        try:
            outcome: PlannerRunOutcome = self._orchestrator.run_processing(
                workspace=workspace,
                upload_path=str(upload_path),
            )
        except Exception as exc:
            logger.exception("Planner processing failed for project_id=%s planner_run_id=%s", project_id, run.id)
            error_code, error_message = classify_processing_error(exc)
            run.status = "failed"
            run.phase = "failed"
            run.progress = 1.0
            run.error_code = error_code
            run.error_message = error_message
            run.finished_at = datetime.now(timezone.utc)
            run.duration_ms = int((time.perf_counter() - started) * 1000)
            if update_project_status:
                self._projects.set_status(db, project, "failed", current_step="processing")
            db.flush()
            return run

        run.duration_ms = int((time.perf_counter() - started) * 1000)
        run.finished_at = datetime.now(timezone.utc)

        if outcome.status == "succeeded":
            run.status = "succeeded"
            run.phase = "completed"
            run.progress = 1.0
            self._register_processing_artifacts(db, artifacts, project_id, run.id, outcome, project_floor_id=project_floor_id)
            if update_project_status:
                self._projects.set_status(db, project, "review", current_step="review")
        else:
            run.status = "failed"
            run.phase = "failed"
            run.progress = 1.0
            if outcome.error_message:
                error_code, error_message = classify_processing_error(outcome.error_message)
                run.error_code = outcome.error_code if outcome.error_code and error_code == "processing_failed" else error_code
                run.error_message = public_planner_error_message(run.error_code, error_message)
            else:
                run.error_code = outcome.error_code or "processing_failed"
                run.error_message = public_planner_error_message(run.error_code, None)
            if update_project_status:
                self._projects.set_status(db, project, "failed", current_step="processing")

        db.flush()
        return run

    def _register_processing_artifacts(
        self,
        db: Session,
        artifacts: ArtifactService,
        project_id: uuid.UUID,
        planner_run_id: uuid.UUID,
        outcome: PlannerRunOutcome,
        project_floor_id: uuid.UUID | None = None,
    ) -> None:
        if outcome.review_bundle_path:
            artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=planner_run_id,
                kind="review_bundle",
                storage_uri=outcome.review_bundle_path,
                mime_type="application/json",
                project_floor_id=project_floor_id,
            )
        if outcome.review_preview_path:
            artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=planner_run_id,
                kind="review_preview",
                storage_uri=outcome.review_preview_path,
                mime_type="image/png",
                project_floor_id=project_floor_id,
            )
        if outcome.roboflow_json_path:
            artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=planner_run_id,
                kind="roboflow_json",
                storage_uri=outcome.roboflow_json_path,
                mime_type="application/json",
                project_floor_id=project_floor_id,
            )
