from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.db.models.planner_run import PlannerRun
from app.db.models.projects import Project
from app.db.models.review import Review
from app.schemas.reviews import RoomCandidate, ReviewArtifactRefs, ReviewResponse, ReviewValidationSummary
from app.services.artifact_service import ArtifactService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.project_service import ProjectNotFoundError, ProjectService


class ReviewNotReadyError(Exception):
    pass


class ReviewConflictError(Exception):
    pass


class ReviewApprovalBlockedError(Exception):
    def __init__(self, validation: ReviewValidationSummary) -> None:
        self.validation = validation
        super().__init__("Review approval is blocked by validation errors.")


REVIEW_CURRENT_STEPS = {"review", "plan-validation", "room-naming", "main-entry", "alarm-panel-location"}
PLAN_ONLY_REVIEW_STEPS = {"review", "plan-validation", "room-naming"}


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
        stage: str | None = None,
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

        current_step = self._review_current_step(stage) if stage else (
            project.current_step if project.current_step in REVIEW_CURRENT_STEPS else "plan-validation"
        )
        # For drawn floorplans we must not presuppose the alarm panel or front
        # door while the user is still drawing (plan-validation). Markers are
        # (re)computed from the finished drawing once they leave that stage.
        is_drawing_drawn = run.pipeline_version == "drawn" and current_step == "plan-validation"
        if is_drawing_drawn:
            review.main_entry_json = None
            review.alarm_panel_location_json = None
            review.electric_board_json = None
        elif current_step not in PLAN_ONLY_REVIEW_STEPS:
            self._apply_suggested_markers(review, bundle)
        else:
            self._sync_alarm_panel_aliases(review)

        validation = self._validate_review_for_step(
            db,
            review,
            bundle,
            project_id=project_id,
            current_step=current_step,
        )
        review.validation_json = validation.model_dump()
        self._projects.set_status(db, project, "review", current_step=current_step)
        self._record_event(db, "review_entered", project_id=project_id, review_id=review.id)
        db.flush()
        return self._response(db, review, bundle, artifacts, validation)

    def autosave(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
        main_entry_json: list[int] | None = None,
        alarm_panel_location_json: list[int] | None = None,
        electric_board_json: list[int] | None = None,
        alarm_panel_criteria_json: dict[str, Any] | None = None,
        room_names_json: list[dict[str, Any]] | None = None,
        current_step: str | None = None,
        struct_patch_json: list[dict[str, int]] | None = None,
        updated_fields: set[str] | None = None,
    ) -> ReviewResponse:
        project = self._projects.get(db, project_id)
        run, bundle = self._processed_run_with_bundle(db, project_id)
        review = self._draft_review(db, project_id, run.id)
        fields = (
            updated_fields
            if updated_fields is not None
            else {
                "main_entry_json",
                "alarm_panel_location_json",
                "electric_board_json",
                "alarm_panel_criteria_json",
                "room_names_json",
                "struct_patch_json",
            }
        )
        self._apply_review_updates(
            review,
            fields=fields,
            main_entry_json=main_entry_json,
            alarm_panel_location_json=alarm_panel_location_json,
            electric_board_json=electric_board_json,
            alarm_panel_criteria_json=alarm_panel_criteria_json,
            room_names_json=room_names_json,
            struct_patch_json=struct_patch_json,
        )

        normalized_step = self._review_current_step(current_step)
        validation = self._validate_review_for_step(
            db,
            review,
            bundle,
            project_id=project_id,
            current_step=normalized_step,
        )
        review.validation_json = validation.model_dump()
        self._projects.set_status(db, project, "review", current_step=normalized_step)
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

        preflight = self._validate_review(review, bundle, require_markers=True, require_room_names=True)
        review.validation_json = preflight.model_dump()
        if preflight.blocking_errors:
            self._record_event(
                db,
                "review_approval_blocked",
                project_id=project_id,
                review_id=review.id,
                blocking_errors=preflight.blocking_errors,
            )
            db.flush()
            raise ReviewApprovalBlockedError(preflight)

        workspace = self._orchestrator.workspace_for_project(project_id, run.id)
        result = self._orchestrator.approve_review(
            review_bundle_path=bundle.storage_uri,
            review_dir=workspace.review_dir,
            struct_patch=review.struct_patch_json or [],
            main_entry=review.main_entry_json,
            electric_board=self._alarm_panel_location(review),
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
        self._apply_room_name_validation(review, bundle, validation)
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
        review.alarm_panel_location_json = result.electric_board
        review.approved_at = datetime.now(timezone.utc)
        self._projects.set_status(db, project, "approved", current_step="risk")
        self._record_event(db, "review_approved", project_id=project_id, review_id=review.id)
        db.flush()

        return self._response(db, review, bundle, artifacts, validation)

    def latest_approved(self, db: Session, project_id: uuid.UUID) -> Review:
        if self.is_multifloor_project(db, project_id):
            return self.anchor_approved_review(db, project_id)
        review = (
            db.query(Review)
            .filter(
                Review.project_id == project_id,
                Review.status == "approved",
                Review.project_floor_id.is_(None),
            )
            .order_by(Review.approved_at.desc(), Review.created_at.desc())
            .first()
        )
        if review is None:
            review = (
                db.query(Review)
                .filter(Review.project_id == project_id, Review.status == "approved")
                .order_by(Review.approved_at.desc(), Review.created_at.desc())
                .first()
            )
        if review is None:
            raise ReviewNotReadyError("Approved review not found for project.")
        return review

    def anchor_approved_review(self, db: Session, project_id: uuid.UUID) -> Review:
        approved_rows = self.approved_reviews_for_project_floors(db, project_id)
        for floor, review in approved_rows:
            if floor.is_main_floor:
                return review
        return approved_rows[0][1]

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

    def room_name_blocking_errors(self, review: Review, bundle: Artifact) -> list[str]:
        candidates = self._room_candidates(bundle, review.room_names_json)
        errors, _, _ = self._room_name_validation(candidates)
        return errors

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
        require_room_names: bool = True,
    ) -> ReviewValidationSummary:
        result = self._orchestrator.validate_review(
            review_bundle_path=bundle.storage_uri,
            struct_patch=review.struct_patch_json or [],
            main_entry=review.main_entry_json,
            electric_board=self._alarm_panel_location(review),
            require_markers=require_markers,
        )
        validation = ReviewValidationSummary(
            blocking_errors=list(result.blocking_errors),
            warnings=list(result.warnings),
            checklist=list(result.checklist),
            error_cells=list(result.error_cells),
            warning_short_cells=list(result.warning_short_cells),
            warning_long_cells=list(result.warning_long_cells),
            approval_allowed=not result.blocking_errors,
        )
        if require_room_names:
            self._apply_room_name_validation(review, bundle, validation)
        return validation

    def _validate_review_for_step(
        self,
        db: Session,
        review: Review,
        bundle: Artifact,
        *,
        project_id: uuid.UUID,
        current_step: str,
        floor_id: uuid.UUID | None = None,
        for_approval: bool = False,
    ) -> ReviewValidationSummary:
        normalized_step = self._review_current_step(current_step)
        has_multiple_floors = self._has_multiple_floors(db, project_id)
        require_room_names = for_approval or normalized_step not in {"review", "plan-validation"}
        if floor_id is None or not has_multiple_floors:
            require_markers = for_approval or normalized_step not in PLAN_ONLY_REVIEW_STEPS
            validation = self._validate_review(
                review,
                bundle,
                require_markers=require_markers,
                require_room_names=require_room_names,
            )
            self._apply_plan_check_geometry_validation(
                db,
                review,
                bundle,
                validation,
                project_id=project_id,
                floor_id=floor_id,
            )
            return validation

        validation = self._validate_review(
            review,
            bundle,
            require_markers=False,
            require_room_names=require_room_names,
        )
        floor = self._floor_for_policy(db, project_id, floor_id)
        if floor is None:
            return validation

        if for_approval or (floor.is_main_floor and normalized_step == "main-entry"):
            main_review = review
            if not floor.is_main_floor:
                main_floor = next(
                    (candidate for candidate in self._floors_for_policy(db, project_id) if candidate.is_main_floor),
                    None,
                )
                if main_floor is not None:
                    main_review = self._review_for_floor(db, project_id, main_floor.id) or review
            if main_review.main_entry_json is None:
                self._add_marker_blocker(
                    validation,
                    item_id="marker_main",
                    label="Main door",
                    message="Main door marker is required on Planta baja.",
                )
            else:
                self._add_marker_check(
                    validation,
                    item_id="marker_main",
                    label="Main door",
                    ok=True,
                )

        if for_approval or normalized_step == "alarm-panel-location":
            panel_count = len(self._panel_reviews_for_project(db, project_id, current_review=review))
            if panel_count == 0:
                self._add_marker_blocker(
                    validation,
                    item_id="marker_board",
                    label="Alarm panel",
                    message="Alarm panel marker is required on one floor.",
                )
            elif panel_count > 1:
                self._add_marker_blocker(
                    validation,
                    item_id="marker_board",
                    label="Alarm panel",
                    message="Alarm panel marker can only be placed on one floor.",
                )
            else:
                self._add_marker_check(
                    validation,
                    item_id="marker_board",
                    label="Alarm panel",
                    ok=True,
                )

        self._apply_plan_check_geometry_validation(
            db,
            review,
            bundle,
            validation,
            project_id=project_id,
            floor_id=floor_id,
        )
        if for_approval or normalized_step not in {"review", "plan-validation"}:
            self._apply_project_room_name_validation(
                db,
                review,
                bundle,
                validation,
                project_id=project_id,
                current_floor_id=floor_id,
            )

        validation.approval_allowed = not validation.blocking_errors
        return validation

    def _add_marker_blocker(
        self,
        validation: ReviewValidationSummary,
        *,
        item_id: str,
        label: str,
        message: str,
    ) -> None:
        if message not in validation.blocking_errors:
            validation.blocking_errors.append(message)
        self._add_marker_check(validation, item_id=item_id, label=label, ok=False, detail=message)
        validation.approval_allowed = False

    def _add_marker_check(
        self,
        validation: ReviewValidationSummary,
        *,
        item_id: str,
        label: str,
        ok: bool,
        detail: str | None = None,
    ) -> None:
        if any(item.get("id") == item_id for item in validation.checklist):
            return
        validation.checklist.append(
            {
                "id": item_id,
                "label": label,
                "ok": ok,
                "blocks_proposal": True,
                "detail": detail,
            }
        )

    def _apply_plan_check_geometry_validation(
        self,
        db: Session,
        review: Review,
        bundle: Artifact,
        validation: ReviewValidationSummary,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID | None,
    ) -> None:
        if not self._requires_ground_floor_door(db, project_id=project_id, floor_id=floor_id):
            return

        message = "Planta baja needs at least one door before continuing. Mark a door in Plan Check."
        has_door = self._review_has_door_cell(bundle, review.struct_patch_json or [])
        if not has_door and message not in validation.blocking_errors:
            validation.blocking_errors.append(message)
        self._add_marker_check(
            validation,
            item_id="ground_floor_door_required",
            label="Ground floor door",
            ok=has_door,
            detail=None if has_door else message,
        )
        validation.approval_allowed = not validation.blocking_errors

    def _requires_ground_floor_door(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID | None,
    ) -> bool:
        floors = self._floors_for_policy(db, project_id)
        if not floors:
            return True
        if floor_id is None:
            return len(floors) == 1
        floor = next((candidate for candidate in floors if candidate.id == floor_id), None)
        if floor is None:
            return len(floors) <= 1
        return len(floors) == 1 or bool(floor.is_main_floor)

    def _review_has_door_cell(self, bundle: Artifact, struct_patch_json: list[dict[str, int]]) -> bool:
        payload = self._load_review_bundle_payload(bundle)
        if payload is None:
            return True
        struct = payload.get("struct")
        if not isinstance(struct, list) or not struct:
            return False

        patched = [list(row) if isinstance(row, list) else [] for row in struct]
        for patch in struct_patch_json or []:
            if not isinstance(patch, dict):
                continue
            row = self._int_value(patch.get("r"))
            col = self._int_value(patch.get("c"))
            value = self._int_value(patch.get("v"))
            if row is None or col is None or value is None:
                continue
            if row < 0 or row >= len(patched) or col < 0 or col >= len(patched[row]):
                continue
            patched[row][col] = value

        return any(self._int_value(cell) == 3 for row in patched for cell in row)

    def _apply_project_room_name_validation(
        self,
        db: Session,
        review: Review,
        bundle: Artifact,
        validation: ReviewValidationSummary,
        *,
        project_id: uuid.UUID,
        current_floor_id: uuid.UUID,
    ) -> None:
        floors = self._floors_for_policy(db, project_id)
        if len(floors) <= 1:
            return

        entries: list[tuple[Any, Review | None, Artifact, list[RoomCandidate]]] = []
        for floor in floors:
            if floor.id == current_floor_id:
                floor_review = review
                floor_bundle = bundle
            else:
                floor_review = self._review_for_floor(db, project_id, floor.id)
                try:
                    _, floor_bundle = self._processed_run_with_bundle_for_floor(db, project_id, floor.id)
                except ReviewNotReadyError:
                    continue
            candidates = self._room_candidates(
                floor_bundle,
                floor_review.room_names_json if floor_review is not None else None,
            )
            entries.append((floor, floor_review, floor_bundle, candidates))

        names_by_normalized: dict[str, list[tuple[Any, RoomCandidate]]] = {}
        for floor, _floor_review, _floor_bundle, candidates in entries:
            floor_missing = False
            for candidate in candidates:
                if candidate.required and not candidate.name:
                    floor_missing = True
                    self._add_project_room_field_error(
                        validation,
                        floor_id=floor.id,
                        current_floor_id=current_floor_id,
                        room_key=candidate.room_key,
                        message="Room name is required.",
                    )
                normalized = self._room_name_key(candidate.name)
                if normalized:
                    names_by_normalized.setdefault(normalized, []).append((floor, candidate))
            if floor_missing:
                message = f"{floor.label} still needs required room names before continuing."
                if message not in validation.blocking_errors:
                    validation.blocking_errors.append(message)

        duplicate_groups = [group for group in names_by_normalized.values() if len(group) > 1]
        for group in duplicate_groups:
            display_name = group[0][1].name or "room"
            locations = ", ".join(f"{floor.label} {candidate.room_key}" for floor, candidate in group)
            message = f'Duplicate room name "{display_name}" is used by {locations}.'
            if message not in validation.blocking_errors:
                validation.blocking_errors.append(message)
            for floor, candidate in group:
                self._add_project_room_field_error(
                    validation,
                    floor_id=floor.id,
                    current_floor_id=current_floor_id,
                    room_key=candidate.room_key,
                    message="Room name must be unique across floors.",
                )

        self._add_marker_check(
            validation,
            item_id="room_names_project_unique",
            label="Unique room names across floors",
            ok=not duplicate_groups,
            detail=None if not duplicate_groups else "Room names must be unique across all floors.",
        )
        validation.approval_allowed = not validation.blocking_errors

    def _add_project_room_field_error(
        self,
        validation: ReviewValidationSummary,
        *,
        floor_id: uuid.UUID,
        current_floor_id: uuid.UUID,
        room_key: str,
        message: str,
    ) -> None:
        field = (
            self._room_name_field(room_key)
            if floor_id == current_floor_id
            else f"floors.{floor_id}.room_names_json.{room_key}.name"
        )
        messages = validation.field_errors.setdefault(field, [])
        if message not in messages:
            messages.append(message)

    def _floors_for_policy(self, db: Session, project_id: uuid.UUID) -> list[Any]:
        from app.services.floor_service import FloorService

        return FloorService().list_floors(db, project_id)

    def _has_multiple_floors(self, db: Session, project_id: uuid.UUID) -> bool:
        return len(self._floors_for_policy(db, project_id)) > 1

    def _floor_for_policy(self, db: Session, project_id: uuid.UUID, floor_id: uuid.UUID) -> Any | None:
        return next((floor for floor in self._floors_for_policy(db, project_id) if floor.id == floor_id), None)

    def _panel_reviews_for_project(
        self,
        db: Session,
        project_id: uuid.UUID,
        *,
        current_review: Review | None = None,
    ) -> list[Review]:
        reviews = (
            db.query(Review)
            .filter(
                Review.project_id == project_id,
                Review.project_floor_id.is_not(None),
                Review.status.in_(("draft", "approved")),
            )
            .order_by(Review.created_at.asc())
            .all()
        )
        if current_review is not None and current_review not in reviews:
            reviews.append(current_review)
        panel_reviews: list[Review] = []
        seen: set[uuid.UUID] = set()
        for row in reviews:
            row_to_check = current_review if current_review is not None and row.id == current_review.id else row
            if row_to_check.id in seen:
                continue
            if self._alarm_panel_location(row_to_check) is not None:
                panel_reviews.append(row_to_check)
                seen.add(row_to_check.id)
        return panel_reviews

    def _normalize_floor_marker_policy(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
        review: Review,
    ) -> None:
        if not self._has_multiple_floors(db, project_id):
            self._sync_alarm_panel_aliases(review)
            return
        floor = self._floor_for_policy(db, project_id, floor_id)
        if floor is not None and not floor.is_main_floor:
            review.main_entry_json = None
        self._sync_alarm_panel_aliases(review)
        if self._alarm_panel_location(review) is not None:
            self._clear_other_panel_markers(db, project_id=project_id, review_id=review.id)

    def _clear_other_panel_markers(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        review_id: uuid.UUID,
    ) -> None:
        others = (
            db.query(Review)
            .filter(
                Review.project_id == project_id,
                Review.project_floor_id.is_not(None),
                Review.id != review_id,
                Review.status.in_(("draft", "approved")),
            )
            .all()
        )
        for other in others:
            other.alarm_panel_location_json = None
            other.electric_board_json = None

    def _apply_suggested_markers_for_floor_step(
        self,
        db: Session,
        review: Review,
        bundle: Artifact,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
        current_step: str,
    ) -> None:
        normalized_step = self._review_current_step(current_step)
        if not self._has_multiple_floors(db, project_id):
            if normalized_step not in PLAN_ONLY_REVIEW_STEPS:
                self._apply_suggested_markers(review, bundle)
            else:
                self._sync_alarm_panel_aliases(review)
            return

        floor = self._floor_for_policy(db, project_id, floor_id)
        if floor is None:
            return
        self._sync_alarm_panel_aliases(review)
        main_entry, electric_board = self._suggest_markers(bundle)
        if floor.is_main_floor and normalized_step in {"main-entry", "alarm-panel-location"} and review.main_entry_json is None:
            review.main_entry_json = main_entry
        if not floor.is_main_floor:
            review.main_entry_json = None
        if (
            normalized_step == "alarm-panel-location"
            and self._alarm_panel_location(review) is None
            and not self._panel_reviews_for_project(db, project_id, current_review=review)
        ):
            review.alarm_panel_location_json = electric_board
            review.electric_board_json = electric_board
        self._normalize_floor_marker_policy(db, project_id=project_id, floor_id=floor_id, review=review)

    def _approval_markers_for_floor(
        self,
        db: Session,
        review: Review,
        bundle: Artifact,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
    ) -> tuple[list[int] | None, list[int] | None, bool, bool]:
        if not self._has_multiple_floors(db, project_id):
            return review.main_entry_json, self._alarm_panel_location(review), True, True
        floor = self._floor_for_policy(db, project_id, floor_id)
        alarm_panel = self._alarm_panel_location(review)
        stores_main = bool(floor and floor.is_main_floor and review.main_entry_json is not None)
        stores_panel = alarm_panel is not None
        main_entry = review.main_entry_json if stores_main else None
        return main_entry, alarm_panel, stores_main, stores_panel

    def _apply_suggested_markers(self, review: Review, bundle: Artifact) -> None:
        self._sync_alarm_panel_aliases(review)
        if review.main_entry_json is not None and self._alarm_panel_location(review) is not None:
            return

        main_entry, electric_board = self._suggest_markers(bundle)
        if review.main_entry_json is None:
            review.main_entry_json = main_entry
        if self._alarm_panel_location(review) is None:
            review.alarm_panel_location_json = electric_board
            review.electric_board_json = electric_board

    def _suggest_markers(self, bundle: Artifact) -> tuple[list[int] | None, list[int] | None]:
        payload = self._load_review_bundle_payload(bundle)
        if payload is None:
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

    def _room_candidates(
        self,
        bundle: Artifact,
        room_names_json: list[dict[str, Any]] | None,
    ) -> list[RoomCandidate]:
        payload = self._load_review_bundle_payload(bundle)
        if payload is None:
            return []

        struct = payload.get("struct")
        struct_matrix = struct if isinstance(struct, list) else None
        names_by_key = self._room_names_by_key(room_names_json)
        candidates: list[RoomCandidate] = []

        for source, matrix_name in (("detected", "rooms"), ("inferred", "rooms_inferred")):
            for room_key, raw_id in self._room_ids(payload.get(matrix_name), source, struct_matrix):
                candidates.append(
                    RoomCandidate(
                        room_key=room_key,
                        source=source,
                        raw_id=raw_id,
                        required=True,
                        name=names_by_key.get(room_key),
                    )
                )

        return candidates

    def _room_ids(
        self,
        matrix: Any,
        source: str,
        struct: list[Any] | None,
    ) -> list[tuple[str, int]]:
        if not isinstance(matrix, list):
            return []

        room_ids: dict[str, int] = {}
        for row_index, row in enumerate(matrix):
            if not isinstance(row, list):
                continue
            for col_index, raw in enumerate(row):
                value = self._int_value(raw)
                if value is None or value == 0:
                    continue
                if source == "detected" and value <= 0:
                    continue
                if struct is not None and self._matrix_value(struct, row_index, col_index) != 4:
                    continue

                if source == "detected":
                    room_key = f"room_{value}"
                else:
                    normalized_id = abs(value) if value < 0 else value
                    room_key = f"room_inferred_{normalized_id}"
                room_ids.setdefault(room_key, value)

        def sort_key(item: tuple[str, int]) -> tuple[int, str]:
            room_key, raw_id = item
            return (abs(raw_id) if source == "inferred" else raw_id, room_key)

        return sorted(room_ids.items(), key=sort_key)

    def _apply_room_name_validation(
        self,
        review: Review,
        bundle: Artifact,
        validation: ReviewValidationSummary,
    ) -> None:
        candidates = self._room_candidates(bundle, review.room_names_json)
        errors, field_errors, checklist = self._room_name_validation(candidates)
        validation.blocking_errors.extend(errors)
        for field, messages in field_errors.items():
            validation.field_errors.setdefault(field, []).extend(messages)
        validation.checklist.extend(checklist)
        validation.approval_allowed = not validation.blocking_errors

    def _room_name_validation(
        self,
        candidates: list[RoomCandidate],
    ) -> tuple[list[str], dict[str, list[str]], list[dict[str, Any]]]:
        if not candidates:
            return [], {}, []

        errors: list[str] = []
        field_errors: dict[str, list[str]] = {}
        missing = [candidate for candidate in candidates if candidate.required and not candidate.name]
        for candidate in missing:
            field = self._room_name_field(candidate.room_key)
            message = "Room name is required."
            field_errors.setdefault(field, []).append(message)
            errors.append(f"Room name is required for {candidate.room_key}.")

        names_by_normalized: dict[str, list[RoomCandidate]] = {}
        for candidate in candidates:
            normalized = self._room_name_key(candidate.name)
            if not normalized:
                continue
            names_by_normalized.setdefault(normalized, []).append(candidate)

        duplicate_groups = [group for group in names_by_normalized.values() if len(group) > 1]
        for group in duplicate_groups:
            display_name = group[0].name or "room"
            room_keys = ", ".join(candidate.room_key for candidate in group)
            errors.append(f'Duplicate room name "{display_name}" is used by {room_keys}.')
            for candidate in group:
                field_errors.setdefault(self._room_name_field(candidate.room_key), []).append(
                    "Room name must be unique."
                )

        checklist = [
            {
                "id": "room_names_required",
                "label": "Required room names",
                "ok": not missing,
                "blocks_proposal": True,
                "detail": None if not missing else f"{len(missing)} room name(s) missing.",
            },
            {
                "id": "room_names_unique",
                "label": "Unique room names",
                "ok": not duplicate_groups,
                "blocks_proposal": True,
                "detail": None if not duplicate_groups else "Room names must be unique.",
            },
        ]
        return errors, field_errors, checklist

    def _room_names_by_key(self, room_names_json: list[dict[str, Any]] | None) -> dict[str, str | None]:
        if not isinstance(room_names_json, list):
            return {}

        names: dict[str, str | None] = {}
        for item in room_names_json:
            if not isinstance(item, dict):
                continue
            room_key = item.get("room_key")
            if not isinstance(room_key, str) or not room_key:
                continue
            normalized = self._normalize_room_name(item.get("name"))
            names[room_key] = normalized or None
        return names

    def _room_name_key(self, name: str | None) -> str:
        return self._normalize_room_name(name).casefold()

    def _normalize_room_name(self, name: Any) -> str:
        if not isinstance(name, str):
            return ""
        return " ".join(name.strip().split())

    def _room_name_field(self, room_key: str) -> str:
        return f"room_names_json.{room_key}.name"

    def _load_review_bundle_payload(self, bundle: Artifact) -> dict[str, Any] | None:
        path = self._artifact_path(bundle.storage_uri)
        if path is None or not path.is_file():
            return None

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) else None

    def _artifact_path(self, storage_uri: str) -> Path | None:
        if storage_uri.startswith("file://"):
            parsed = urlparse(storage_uri)
            return Path(unquote(parsed.path))
        return Path(storage_uri)

    def _matrix_value(self, matrix: list[Any], row: int, col: int) -> int | None:
        if row < 0 or row >= len(matrix):
            return None
        values = matrix[row]
        if not isinstance(values, list) or col < 0 or col >= len(values):
            return None
        return self._int_value(values[col])

    def _int_value(self, value: Any) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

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
        alarm_panel_location = self._alarm_panel_location(review)
        run = db.get(PlannerRun, review.planner_run_id) if review.planner_run_id else None
        floorplan_source = "drawn" if run is not None and run.pipeline_version == "drawn" else "detected"

        return ReviewResponse(
            review_id=review.id,
            project_id=review.project_id,
            floor_id=review.project_floor_id,
            planner_run_id=review.planner_run_id,
            floorplan_source=floorplan_source,
            status=review.status,
            main_entry_json=review.main_entry_json,
            alarm_panel_location_json=alarm_panel_location,
            electric_board_json=alarm_panel_location,
            alarm_panel_criteria_json=review.alarm_panel_criteria_json,
            room_candidates=self._room_candidates(bundle, review.room_names_json),
            room_names_json=review.room_names_json,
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

    def _apply_review_updates(
        self,
        review: Review,
        *,
        fields: set[str],
        main_entry_json: list[int] | None,
        alarm_panel_location_json: list[int] | None,
        electric_board_json: list[int] | None,
        alarm_panel_criteria_json: dict[str, Any] | None,
        room_names_json: list[dict[str, Any]] | None,
        struct_patch_json: list[dict[str, int]] | None,
    ) -> None:
        if "main_entry_json" in fields:
            review.main_entry_json = main_entry_json
        if "struct_patch_json" in fields:
            review.struct_patch_json = struct_patch_json or []
        if "alarm_panel_criteria_json" in fields:
            review.alarm_panel_criteria_json = alarm_panel_criteria_json
        if "room_names_json" in fields:
            review.room_names_json = room_names_json

        alarm_panel_sent = "alarm_panel_location_json" in fields
        electric_board_sent = "electric_board_json" in fields
        if alarm_panel_sent and electric_board_sent and alarm_panel_location_json != electric_board_json:
            raise ReviewConflictError(
                "alarm_panel_location_json and electric_board_json must match when both are provided."
            )
        if alarm_panel_sent or electric_board_sent:
            marker = alarm_panel_location_json if alarm_panel_sent else electric_board_json
            review.alarm_panel_location_json = marker
            review.electric_board_json = marker
        else:
            self._sync_alarm_panel_aliases(review)

    def _alarm_panel_location(self, review: Review) -> list[int] | None:
        return (
            review.alarm_panel_location_json
            if review.alarm_panel_location_json is not None
            else review.electric_board_json
        )

    def _sync_alarm_panel_aliases(self, review: Review) -> None:
        marker = self._alarm_panel_location(review)
        if marker is None:
            return
        review.alarm_panel_location_json = marker
        review.electric_board_json = marker

    def _review_current_step(self, current_step: str | None) -> str:
        if current_step is None:
            return "plan-validation"
        normalized = current_step.strip()
        if normalized not in REVIEW_CURRENT_STEPS:
            raise ReviewConflictError("Unsupported review current step.")
        return normalized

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

    def _processed_run_with_bundle_for_floor(
        self,
        db: Session,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
    ) -> tuple[PlannerRun, Artifact]:
        run = (
            db.query(PlannerRun)
            .filter(
                PlannerRun.project_id == project_id,
                PlannerRun.project_floor_id == floor_id,
                PlannerRun.status == "succeeded",
            )
            .order_by(PlannerRun.created_at.desc())
            .first()
        )
        if run is None:
            raise ReviewNotReadyError("Floor does not have a successful planner run.")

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
        if bundle is None:
            raise ReviewNotReadyError("Floor review bundle not found.")
        return run, bundle

    def _review_for_floor(self, db: Session, project_id: uuid.UUID, floor_id: uuid.UUID) -> Review | None:
        return (
            db.query(Review)
            .filter(
                Review.project_id == project_id,
                Review.project_floor_id == floor_id,
                Review.status.in_(("draft", "approved")),
            )
            .order_by(Review.created_at.desc())
            .first()
        )

    def load_for_floor(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
        artifacts: ArtifactService,
        stage: str | None = None,
    ) -> ReviewResponse:
        project = self._projects.get(db, project_id)
        run, bundle = self._processed_run_with_bundle_for_floor(db, project_id, floor_id)
        review = self._review_for_floor(db, project_id, floor_id)
        if review is None:
            review = Review(
                project_id=project_id,
                project_floor_id=floor_id,
                planner_run_id=run.id,
                status="draft",
                struct_patch_json=[],
            )
            db.add(review)
            db.flush()

        if review.status == "approved":
            validation_payload = review.validation_json or {}
            validation = ReviewValidationSummary.model_validate(validation_payload)
            return self._response(db, review, bundle, artifacts, validation)

        current_step = self._review_current_step(stage) if stage else (
            project.current_step if project.current_step in REVIEW_CURRENT_STEPS else "plan-validation"
        )
        is_drawing_drawn = run.pipeline_version == "drawn" and current_step == "plan-validation"
        if is_drawing_drawn:
            review.main_entry_json = None
            review.alarm_panel_location_json = None
            review.electric_board_json = None
        else:
            self._apply_suggested_markers_for_floor_step(
                db,
                review,
                bundle,
                project_id=project_id,
                floor_id=floor_id,
                current_step=current_step,
            )

        validation = self._validate_review_for_step(
            db,
            review,
            bundle,
            project_id=project_id,
            floor_id=floor_id,
            current_step=current_step,
        )
        review.validation_json = validation.model_dump()
        self._projects.set_status(db, project, "review", current_step=current_step)
        db.flush()
        return self._response(db, review, bundle, artifacts, validation)

    def _draft_review_for_floor(
        self,
        db: Session,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
        planner_run_id: uuid.UUID,
    ) -> Review:
        review = self._review_for_floor(db, project_id, floor_id)
        if review is not None and review.status == "approved":
            raise ReviewConflictError("Review is already approved for this floor.")
        if review is None or review.status == "superseded":
            review = Review(
                project_id=project_id,
                project_floor_id=floor_id,
                planner_run_id=planner_run_id,
                status="draft",
                struct_patch_json=[],
            )
            db.add(review)
            db.flush()
        elif review.planner_run_id != planner_run_id:
            review.planner_run_id = planner_run_id
            db.flush()
        return review

    def autosave_for_floor(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
        artifacts: ArtifactService,
        main_entry_json: list[int] | None = None,
        alarm_panel_location_json: list[int] | None = None,
        electric_board_json: list[int] | None = None,
        alarm_panel_criteria_json: dict[str, Any] | None = None,
        room_names_json: list[dict[str, Any]] | None = None,
        current_step: str | None = None,
        struct_patch_json: list[dict[str, int]] | None = None,
        updated_fields: set[str] | None = None,
    ) -> ReviewResponse:
        project = self._projects.get(db, project_id)
        run, bundle = self._processed_run_with_bundle_for_floor(db, project_id, floor_id)
        review = self._draft_review_for_floor(db, project_id, floor_id, run.id)
        fields = (
            updated_fields
            if updated_fields is not None
            else {
                "main_entry_json",
                "alarm_panel_location_json",
                "electric_board_json",
                "alarm_panel_criteria_json",
                "room_names_json",
                "struct_patch_json",
            }
        )
        self._apply_review_updates(
            review,
            fields=fields,
            main_entry_json=main_entry_json,
            alarm_panel_location_json=alarm_panel_location_json,
            electric_board_json=electric_board_json,
            alarm_panel_criteria_json=alarm_panel_criteria_json,
            room_names_json=room_names_json,
            struct_patch_json=struct_patch_json,
        )
        normalized_step = self._review_current_step(current_step)
        self._normalize_floor_marker_policy(db, project_id=project_id, floor_id=floor_id, review=review)
        validation = self._validate_review_for_step(
            db,
            review,
            bundle,
            project_id=project_id,
            floor_id=floor_id,
            current_step=normalized_step,
        )
        review.validation_json = validation.model_dump()
        self._projects.set_status(db, project, "review", current_step=normalized_step)
        self._record_event(db, "review_draft_saved", project_id=project_id, review_id=review.id, floor_id=floor_id)
        db.flush()
        return self._response(db, review, bundle, artifacts, validation)

    def approve_for_floor(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
        artifacts: ArtifactService,
        require_markers: bool = True,
    ) -> ReviewResponse:
        from app.services.floor_service import FloorService

        project = self._projects.get(db, project_id)
        floor = FloorService().get_floor(db, project_id, floor_id)
        run, bundle = self._processed_run_with_bundle_for_floor(db, project_id, floor_id)
        review = self._review_for_floor(db, project_id, floor_id)
        if review is None:
            raise ReviewNotReadyError("Review draft not found for floor.")

        self._normalize_floor_marker_policy(db, project_id=project_id, floor_id=floor_id, review=review)
        approval_main_entry, approval_panel, stores_main, stores_panel = self._approval_markers_for_floor(
            db,
            review,
            bundle,
            project_id=project_id,
            floor_id=floor_id,
        )
        approval_requires_markers = require_markers and not self._has_multiple_floors(db, project_id)
        preflight = self._validate_review_for_step(
            db,
            review,
            bundle,
            project_id=project_id,
            floor_id=floor_id,
            current_step="alarm-panel-location",
            for_approval=require_markers,
        )
        review.validation_json = preflight.model_dump()
        if preflight.blocking_errors:
            raise ReviewApprovalBlockedError(preflight)

        workspace = self._orchestrator.workspace_for_project(project_id, run.id)
        result = self._orchestrator.approve_review(
            review_bundle_path=bundle.storage_uri,
            review_dir=workspace.review_dir,
            struct_patch=review.struct_patch_json or [],
            main_entry=approval_main_entry,
            electric_board=approval_panel,
            require_markers=approval_requires_markers,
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
        self._apply_room_name_validation(review, bundle, validation)
        review.validation_json = validation.model_dump()
        if not result.approved or result.blocking_errors:
            raise ReviewApprovalBlockedError(validation)

        if result.review_approved_path:
            approved_artifact = artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=run.id,
                kind="review_approved",
                storage_uri=result.review_approved_path,
                mime_type="application/json",
                metadata_json={"review_id": str(review.id), "floor_id": str(floor_id)},
            )
            approved_artifact.project_floor_id = floor_id
            review.approved_artifact_id = approved_artifact.id

        if result.corrected_preview_path:
            corrected_preview = artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=run.id,
                kind="corrected_preview",
                storage_uri=result.corrected_preview_path,
                mime_type="image/png",
                metadata_json={"review_id": str(review.id), "floor_id": str(floor_id)},
            )
            corrected_preview.project_floor_id = floor_id
            review.corrected_preview_artifact_id = corrected_preview.id

        review.status = "approved"
        review.project_floor_id = floor_id
        review.main_entry_json = result.main_entry if stores_main else None
        review.electric_board_json = result.electric_board if stores_panel else None
        review.alarm_panel_location_json = result.electric_board if stores_panel else None
        review.approved_at = datetime.now(timezone.utc)
        floor.status = "approved"
        db.flush()

        if self.all_floors_approved(db, project_id):
            self._projects.set_status(db, project, "approved", current_step="risk")
        else:
            self._projects.set_status(db, project, "review", current_step="alarm-panel-location")

        self._record_event(db, "review_approved", project_id=project_id, review_id=review.id, floor_id=floor_id)
        db.flush()
        return self._response(db, review, bundle, artifacts, validation)

    def approved_reviews_for_project_floors(
        self,
        db: Session,
        project_id: uuid.UUID,
    ) -> list[tuple[Any, Review]]:
        from app.db.models.project_floor import ProjectFloor
        from app.services.floor_service import FloorService

        floors = FloorService().list_floors(db, project_id)
        if not floors:
            raise ReviewNotReadyError("Project has no configured floors.")

        approved_rows: list[tuple[ProjectFloor, Review]] = []
        for floor in floors:
            review = (
                db.query(Review)
                .filter(
                    Review.project_id == project_id,
                    Review.project_floor_id == floor.id,
                    Review.status == "approved",
                )
                .order_by(Review.approved_at.desc(), Review.created_at.desc())
                .first()
            )
            if review is None:
                raise ReviewNotReadyError(f"Approved review missing for {floor.label}.")
            approved_rows.append((floor, review))
        return approved_rows

    def all_floors_approved(self, db: Session, project_id: uuid.UUID) -> bool:
        from app.services.floor_service import FloorService

        floors = FloorService().list_floors(db, project_id)
        if not floors:
            return False
        try:
            self.approved_reviews_for_project_floors(db, project_id)
        except ReviewNotReadyError:
            return False
        return True

    def is_multifloor_project(self, db: Session, project_id: uuid.UUID) -> bool:
        from app.services.floor_service import FloorService

        return len(FloorService().list_floors(db, project_id)) > 0
