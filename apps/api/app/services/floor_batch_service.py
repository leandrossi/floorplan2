from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.api_responses import build_project_response
from app.db.models.floorplan_upload import FloorplanUpload
from app.db.models.planner_run import PlannerRun
from app.db.models.project_floor import ProjectFloor
from app.db.models.projects import Project
from app.schemas.projects import ProjectResponse
from app.services.artifact_service import ArtifactService
from app.services.drawn_floorplan_service import DrawnFloorplanService
from app.services.floor_service import FloorService, FloorsNotReadyError, PROCESSED_FLOOR_STATUSES
from app.services.planner_run_service import PlannerRunService
from app.services.project_service import ProjectService
from app.services.template_floorplan_service import TemplateFloorplanService


class FloorBatchService:
    def __init__(
        self,
        floor_service: FloorService | None = None,
        planner_runs: PlannerRunService | None = None,
        templates: TemplateFloorplanService | None = None,
        project_service: ProjectService | None = None,
        drawn: DrawnFloorplanService | None = None,
    ) -> None:
        self._floors = floor_service or FloorService()
        self._planner_runs = planner_runs or PlannerRunService()
        self._templates = templates or TemplateFloorplanService()
        self._projects = project_service or ProjectService()
        self._drawn = drawn or DrawnFloorplanService()

    def process_batch(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        storage,
        artifacts: ArtifactService,
    ) -> ProjectResponse:
        project = self._projects.get(db, project_id)
        floors = self._floors.list_floors(db, project_id)
        if not floors:
            raise FloorsNotReadyError([], "No floors configured.")

        if any(floor.status == "pending_source" for floor in floors):
            incomplete = [floor.id for floor in floors if floor.status == "pending_source"]
            raise FloorsNotReadyError(incomplete, "All floors must be configured before processing.")

        pending = [floor for floor in floors if floor.status == "source_configured"]
        if not pending:
            if all(floor.status in PROCESSED_FLOOR_STATUSES for floor in floors):
                self._floors.lock_floors(db, project)
                self._projects.set_status(db, project, "review", current_step="plan-validation")
                db.flush()
                return build_project_response(
                    db,
                    project,
                    artifacts=artifacts,
                    active_upload=self._projects.latest_upload(db, project_id),
                    latest_run=self._projects.latest_planner_run(db, project_id),
                )
            raise FloorsNotReadyError([], "No floors are waiting to be processed.")

        source_type = project.global_source_type
        processed_floor_ids: list[uuid.UUID] = []

        try:
            for floor in floors:
                if floor.status != "source_configured":
                    continue
                self._floors.set_floor_status(db, floor, "processing")
                db.flush()
                try:
                    if source_type in ("upload", "generated"):
                        self._process_upload_floor(db, project, floor, storage)
                    elif source_type == "template":
                        self._process_template_floor(db, project, floor, artifacts)
                    elif source_type == "drawn":
                        self._mark_drawn_floor_ready(db, project.id, floor)
                    else:
                        raise FloorsNotReadyError([], f"Unsupported source type: {source_type}")
                except FloorsNotReadyError as exc:
                    self._floors.set_floor_status(db, floor, "source_configured")
                    db.flush()
                    raise FloorsNotReadyError(
                        exc.floor_ids,
                        str(exc),
                        processed_floor_ids=processed_floor_ids,
                    ) from exc

                self._floors.set_floor_status(db, floor, "ready_for_review")
                processed_floor_ids.append(floor.id)
                db.flush()
        except FloorsNotReadyError:
            raise

        self._floors.lock_floors(db, project)
        self._projects.set_status(db, project, "review", current_step="plan-validation")
        db.flush()

        return build_project_response(
            db,
            project,
            artifacts=artifacts,
            active_upload=self._projects.latest_upload(db, project_id),
            latest_run=self._projects.latest_planner_run(db, project_id),
        )

    def maybe_auto_process_single_floor(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        storage,
        artifacts: ArtifactService,
    ) -> ProjectResponse | None:
        floors = self._floors.list_floors(db, project_id)
        if len(floors) != 1:
            return None
        if not self._floors.all_floors_source_configured(db, project_id):
            return None
        return self.process_batch(db, project_id=project_id, storage=storage, artifacts=artifacts)

    def _latest_upload_for_floor(self, db: Session, floor_id: uuid.UUID) -> FloorplanUpload | None:
        return (
            db.query(FloorplanUpload)
            .filter(FloorplanUpload.project_floor_id == floor_id, FloorplanUpload.validation_status == "valid")
            .order_by(FloorplanUpload.created_at.desc())
            .first()
        )

    def _process_upload_floor(
        self,
        db: Session,
        project: Project,
        floor: ProjectFloor,
        storage,
    ) -> None:
        upload = self._latest_upload_for_floor(db, floor.id)
        if upload is None:
            raise FloorsNotReadyError([floor.id], f"Missing upload for {floor.label}.")
        run = self._planner_runs.create_and_execute(
            db,
            project_id=project.id,
            floorplan_upload_id=upload.id,
            storage=storage,
            project_floor_id=floor.id,
            update_project_status=False,
        )
        if run.status != "succeeded":
            raise FloorsNotReadyError([floor.id], f"Processing failed for {floor.label}.")

    def _process_template_floor(
        self,
        db: Session,
        project: Project,
        floor: ProjectFloor,
        artifacts: ArtifactService,
    ) -> None:
        if not floor.template_id:
            raise FloorsNotReadyError([floor.id], f"Missing template for {floor.label}.")
        template = self._templates.get_active_template(db, floor.template_id)
        self._templates.materialize_for_floor(
            db,
            project_id=project.id,
            floor=floor,
            template=template,
            artifacts=artifacts,
        )

    def _mark_drawn_floor_ready(
        self,
        db: Session,
        project_id: uuid.UUID,
        floor: ProjectFloor,
    ) -> None:
        run = (
            db.query(PlannerRun)
            .filter(
                PlannerRun.project_floor_id == floor.id,
                PlannerRun.pipeline_version == "drawn",
                PlannerRun.status == "succeeded",
            )
            .order_by(PlannerRun.created_at.desc())
            .first()
        )
        if run is None:
            raise FloorsNotReadyError([floor.id], f"Missing drawn floorplan for {floor.label}.")
        if not self._drawn.run_has_drawn_interior(db, project_id, run):
            raise FloorsNotReadyError(
                [floor.id],
                f"Finish drawing for {floor.label} before continuing.",
            )
