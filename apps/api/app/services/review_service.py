from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.db.models.planner_run import PlannerRun
from app.db.models.projects import Project
from app.db.models.review import Review
from app.schemas.reviews import ReviewArtifactRefs, ReviewResponse, ReviewValidationSummary
from app.services.artifact_service import ArtifactService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.project_service import ProjectNotFoundError, ProjectService


class ReviewNotReadyError(Exception):
    pass


class ReviewApprovalBlockedError(Exception):
    def __init__(self, validation: ReviewValidationSummary) -> None:
        self.validation = validation
        super().__init__("Review approval is blocked by validation errors.")


class ReviewService:
    def __init__(
        self,
        orchestrator: PlannerOrchestrator | None = None,
        project_service: ProjectService | None = None,
        event_service: EventService | None = None,
    ) -> None:
        self._orchestrator = orchestrator or PlannerOrchestrator()
        self._projects = project_service or ProjectService()
        self._events = event_service

    def load(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
    ) -> ReviewResponse:
        project = self._projects.get(db, project_id)
        run, bundle = self._processed_run_with_bundle(db, project_id)
        review = self._latest_review(db, project_id)
        if review is None:
            review = Review(
                project_id=project_id,
                planner_run_id=run.id,
                status="draft",
                struct_patch_json=[],
            )
            db.add(review)
            db.flush()
        self._apply_suggested_markers(review, bundle)

        validation = self._validate_review(review, bundle, require_markers=True)
        review.validation_json = validation.model_dump()
        self._projects.set_status(db, project, "review", current_step="review")
        self._record_event(db, "review_entered", project_id=project_id, review_id=review.id)
        db.flush()
        return self._response(db, review, bundle, artifacts, validation)

    def autosave(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
        main_entry_json: list[int] | None,
        electric_board_json: list[int] | None,
        struct_patch_json: list[dict[str, int]],
    ) -> ReviewResponse:
        project = self._projects.get(db, project_id)
        run, bundle = self._processed_run_with_bundle(db, project_id)
        review = self._draft_review(db, project_id, run.id)
        review.main_entry_json = main_entry_json
        review.electric_board_json = electric_board_json
        review.struct_patch_json = struct_patch_json

        validation = self._validate_review(review, bundle, require_markers=True)
        review.validation_json = validation.model_dump()
        self._projects.set_status(db, project, "review", current_step="review")
        self._record_event(db, "review_draft_saved", project_id=project_id, review_id=review.id)
        db.flush()
        return self._response(db, review, bundle, artifacts, validation)

    def approve(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
    ) -> ReviewResponse:
        project = self._projects.get(db, project_id)
        run, bundle = self._processed_run_with_bundle(db, project_id)
        review = self._latest_review(db, project_id)
        if review is None:
            raise ReviewNotReadyError("Review draft not found.")

        workspace = self._orchestrator.workspace_for_project(project_id, run.id)
        result = self._orchestrator.approve_review(
            review_bundle_path=bundle.storage_uri,
            review_dir=workspace.review_dir,
            struct_patch=review.struct_patch_json or [],
            main_entry=review.main_entry_json,
            electric_board=review.electric_board_json,
        )
        validation = ReviewValidationSummary(
            blocking_errors=list(result.blocking_errors),
            warnings=list(result.warnings),
            checklist=list(result.checklist),
            error_cells=list(result.error_cells),
            warning_short_cells=list(result.warning_short_cells),
            warning_long_cells=list(result.warning_long_cells),
            approval_allowed=result.approved and not result.blocking_errors,
        )
        review.validation_json = validation.model_dump()

        if not result.approved or result.blocking_errors:
            self._record_event(
                db,
                "review_approval_blocked",
                project_id=project_id,
                review_id=review.id,
                blocking_errors=result.blocking_errors,
            )
            db.flush()
            raise ReviewApprovalBlockedError(validation)

        approved_artifact = None
        if result.review_approved_path:
            approved_artifact = artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=run.id,
                kind="review_approved",
                storage_uri=result.review_approved_path,
                mime_type="application/json",
                metadata_json={"review_id": str(review.id)},
            )
            review.approved_artifact_id = approved_artifact.id

        corrected_preview = None
        if result.corrected_preview_path:
            corrected_preview = artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=run.id,
                kind="corrected_preview",
                storage_uri=result.corrected_preview_path,
                mime_type="image/png",
                metadata_json={"review_id": str(review.id)},
            )
            review.corrected_preview_artifact_id = corrected_preview.id

        review.status = "approved"
        review.main_entry_json = result.main_entry
        review.electric_board_json = result.electric_board
        review.approved_at = datetime.now(timezone.utc)
        self._projects.set_status(db, project, "approved", current_step="risk")
        self._record_event(db, "review_approved", project_id=project_id, review_id=review.id)
        db.flush()

        return self._response(db, review, bundle, artifacts, validation)

    def latest_approved(self, db: Session, project_id: uuid.UUID) -> Review:
        review = (
            db.query(Review)
            .filter(Review.project_id == project_id, Review.status == "approved")
            .order_by(Review.approved_at.desc(), Review.created_at.desc())
            .first()
        )
        if review is None:
            raise ReviewNotReadyError("Approved review not found for project.")
        return review

    def review_bundle_for(self, db: Session, review: Review) -> Artifact:
        bundle = (
            db.query(Artifact)
            .filter(
                Artifact.project_id == review.project_id,
                Artifact.planner_run_id == review.planner_run_id,
                Artifact.kind == "review_bundle",
            )
            .order_by(Artifact.created_at.desc())
            .first()
        )
        if bundle is None:
            raise ReviewNotReadyError("Review bundle artifact not found.")
        return bundle

    def _processed_run_with_bundle(
        self,
        db: Session,
        project_id: uuid.UUID,
    ) -> tuple[PlannerRun, Artifact]:
        try:
            self._projects.get(db, project_id)
        except ProjectNotFoundError:
            raise

        runs = (
            db.query(PlannerRun)
            .filter(PlannerRun.project_id == project_id, PlannerRun.status == "succeeded")
            .order_by(PlannerRun.created_at.desc())
            .all()
        )
        for run in runs:
            bundle = (
                db.query(Artifact)
                .filter(
                    Artifact.project_id == project_id,
                    Artifact.planner_run_id == run.id,
                    Artifact.kind == "review_bundle",
                )
                .order_by(Artifact.created_at.desc())
                .first()
            )
            if bundle is not None:
                return run, bundle

        raise ReviewNotReadyError("Project does not have a successful planner run with a review bundle.")

    def _latest_review(self, db: Session, project_id: uuid.UUID) -> Review | None:
        return (
            db.query(Review)
            .filter(Review.project_id == project_id)
            .order_by(Review.created_at.desc())
            .first()
        )

    def _draft_review(self, db: Session, project_id: uuid.UUID, planner_run_id: uuid.UUID) -> Review:
        review = self._latest_review(db, project_id)
        if review is None or review.status == "approved":
            review = Review(
                project_id=project_id,
                planner_run_id=planner_run_id,
                status="draft",
                struct_patch_json=[],
            )
            db.add(review)
            db.flush()
        return review

    def _validate_review(
        self,
        review: Review,
        bundle: Artifact,
        *,
        require_markers: bool,
    ) -> ReviewValidationSummary:
        result = self._orchestrator.validate_review(
            review_bundle_path=bundle.storage_uri,
            struct_patch=review.struct_patch_json or [],
            main_entry=review.main_entry_json,
            electric_board=review.electric_board_json,
            require_markers=require_markers,
        )
        return ReviewValidationSummary(
            blocking_errors=list(result.blocking_errors),
            warnings=list(result.warnings),
            checklist=list(result.checklist),
            error_cells=list(result.error_cells),
            warning_short_cells=list(result.warning_short_cells),
            warning_long_cells=list(result.warning_long_cells),
            approval_allowed=not result.blocking_errors,
        )

    def _apply_suggested_markers(self, review: Review, bundle: Artifact) -> None:
        if review.main_entry_json is not None and review.electric_board_json is not None:
            return

        main_entry, electric_board = self._suggest_markers(bundle)
        if review.main_entry_json is None:
            review.main_entry_json = main_entry
        if review.electric_board_json is None:
            review.electric_board_json = electric_board

    def _suggest_markers(self, bundle: Artifact) -> tuple[list[int] | None, list[int] | None]:
        path = Path(bundle.storage_uri)
        if not path.is_file():
            return None, None

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None, None

        struct = payload.get("struct")
        if not isinstance(struct, list) or not struct:
            return None, None

        height = len(struct)
        width = max((len(row) for row in struct if isinstance(row, list)), default=0)

        def value_at(row: int, col: int) -> int | None:
            if row < 0 or row >= height:
                return None
            values = struct[row]
            if not isinstance(values, list) or col < 0 or col >= len(values):
                return None
            try:
                return int(values[col])
            except (TypeError, ValueError):
                return None

        def touches_exterior(row: int, col: int) -> bool:
            return any(
                value_at(row + dr, col + dc) == 0
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
            )

        door_candidates: list[list[int]] = []
        interior_candidates: list[list[int]] = []
        for row, values in enumerate(struct):
            if not isinstance(values, list):
                continue
            for col, raw in enumerate(values):
                try:
                    value = int(raw)
                except (TypeError, ValueError):
                    continue
                if value == 3:
                    door_candidates.append([row, col])
                elif value == 4:
                    interior_candidates.append([row, col])

        main_entry = next(
            (candidate for candidate in door_candidates if touches_exterior(candidate[0], candidate[1])),
            door_candidates[0] if door_candidates else None,
        )
        center_row = height / 2
        center_col = width / 2
        electric_board = min(
            interior_candidates,
            key=lambda cell: abs(cell[0] - center_row) + abs(cell[1] - center_col),
            default=None,
        )
        return main_entry, electric_board

    def _response(
        self,
        db: Session,
        review: Review,
        bundle: Artifact,
        artifacts: ArtifactService,
        validation: ReviewValidationSummary,
    ) -> ReviewResponse:
        preview = (
            db.query(Artifact)
            .filter(
                Artifact.project_id == review.project_id,
                Artifact.planner_run_id == review.planner_run_id,
                Artifact.kind == "review_preview",
            )
            .order_by(Artifact.created_at.desc())
            .first()
        )
        corrected = db.get(Artifact, review.corrected_preview_artifact_id) if review.corrected_preview_artifact_id else None

        return ReviewResponse(
            review_id=review.id,
            project_id=review.project_id,
            planner_run_id=review.planner_run_id,
            status=review.status,
            main_entry_json=review.main_entry_json,
            electric_board_json=review.electric_board_json,
            struct_patch_json=review.struct_patch_json or [],
            validation=validation,
            artifacts=ReviewArtifactRefs(
                review_bundle_artifact_id=bundle.id,
                review_bundle_url=artifacts.public_url(bundle),
                review_preview_url=artifacts.public_url(preview) if preview else None,
                approved_artifact_id=review.approved_artifact_id,
                corrected_preview_url=artifacts.public_url(corrected) if corrected else None,
            ),
            approved_at=review.approved_at,
        )

    def _record_event(self, db: Session, event_name: str, *, project_id: uuid.UUID, **properties: Any) -> None:
        if self._events is None:
            return
        self._events.record(
            db,
            event_name=event_name,
            project_id=project_id,
            properties={key: self._jsonable(value) for key, value in properties.items()} or None,
        )

    def _jsonable(self, value: Any) -> Any:
        if isinstance(value, uuid.UUID):
            return str(value)
        if isinstance(value, list):
            return [self._jsonable(item) for item in value]
        if isinstance(value, dict):
            return {key: self._jsonable(item) for key, item in value.items()}
        return value
