from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.db.models.project_floor import ProjectFloor
from app.db.models.review import Review
from app.schemas.risk import FloorRiskEntry, RiskResponse
from app.services.artifact_service import ArtifactService
from app.services.event_service import EventService
from app.services.floor_service import FloorService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.project_service import ProjectService
from app.services.review_service import ReviewNotReadyError, ReviewService


class RiskService:
    def __init__(
        self,
        orchestrator: PlannerOrchestrator | None = None,
        project_service: ProjectService | None = None,
        review_service: ReviewService | None = None,
        event_service: EventService | None = None,
        floor_service: FloorService | None = None,
    ) -> None:
        self._orchestrator = orchestrator or PlannerOrchestrator()
        self._projects = project_service or ProjectService()
        self._reviews = review_service or ReviewService(orchestrator=self._orchestrator)
        self._events = event_service
        self._floors = floor_service or FloorService()

    def generate(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
        regenerate: bool = False,
    ) -> RiskResponse:
        project = self._projects.get(db, project_id)
        if self._reviews.is_multifloor_project(db, project_id):
            return self._generate_multifloor(db, project=project, project_id=project_id, artifacts=artifacts, regenerate=regenerate)

        review = self._reviews.latest_approved(db, project_id)
        entry = self._generate_for_review(
            db,
            project_id=project_id,
            floor=None,
            review=review,
            artifacts=artifacts,
            regenerate=regenerate,
        )
        self._projects.set_status(db, project, "diagnosed", current_step="risk")
        db.flush()
        return RiskResponse(
            status="ready",
            review_id=review.id,
            artifact_id=entry.artifact_id,
            summary_text=entry.summary_text,
            risk_overlay_url=entry.risk_overlay_url,
            legend=entry.legend,
            details=entry.details,
        )

    def get_for_floor(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
        artifacts: ArtifactService,
    ) -> FloorRiskEntry:
        floor = self._floors.get_floor(db, project_id, floor_id)
        review = (
            db.query(Review)
            .filter(
                Review.project_id == project_id,
                Review.project_floor_id == floor_id,
                Review.status == "approved",
            )
            .order_by(Review.approved_at.desc(), Review.created_at.desc())
            .first()
        )
        if review is None:
            raise ReviewNotReadyError(f"Approved review missing for {floor.label}.")

        artifact = self._existing_risk_artifact(db, project_id, review.id, floor_id=floor_id)
        if artifact is None:
            raise ValueError(f"Risk visualization missing for {floor.label}.")

        metadata = artifact.metadata_json or {}
        return FloorRiskEntry(
            floor_id=floor_id,
            floor_index=floor.floor_index,
            review_id=review.id,
            artifact_id=artifact.id,
            summary_text=str(metadata.get("summary_text") or ""),
            risk_overlay_url=artifacts.public_url(artifact),
            legend=list(metadata.get("legend") or []),
            details=list(metadata.get("details") or []),
        )

    def _generate_multifloor(
        self,
        db: Session,
        *,
        project,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
        regenerate: bool,
    ) -> RiskResponse:
        approved_rows = self._reviews.approved_reviews_for_project_floors(db, project_id)
        floor_entries: list[FloorRiskEntry] = []
        for floor, review in approved_rows:
            entry = self._generate_for_review(
                db,
                project_id=project_id,
                floor=floor,
                review=review,
                artifacts=artifacts,
                regenerate=regenerate,
            )
            floor_entries.append(entry)

        if len(floor_entries) != len(approved_rows):
            raise ValueError("Risk visualization missing for one or more floors.")

        anchor_review = self._reviews.anchor_approved_review(db, project_id)
        anchor_entry = next(entry for entry in floor_entries if entry.review_id == anchor_review.id)
        self._projects.set_status(db, project, "diagnosed", current_step="risk")
        if self._events is not None:
            self._events.record(
                db,
                event_name="risk_generated",
                project_id=project_id,
                properties={
                    "review_id": str(anchor_review.id),
                    "floor_count": len(floor_entries),
                },
            )
        db.flush()
        return RiskResponse(
            status="ready",
            review_id=anchor_review.id,
            artifact_id=anchor_entry.artifact_id,
            summary_text=anchor_entry.summary_text,
            risk_overlay_url=anchor_entry.risk_overlay_url,
            legend=anchor_entry.legend,
            details=anchor_entry.details,
            floor_risks=floor_entries,
        )

    def _generate_for_review(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor: ProjectFloor | None,
        review: Review,
        artifacts: ArtifactService,
        regenerate: bool,
    ) -> FloorRiskEntry:
        bundle = self._reviews.review_bundle_for(db, review)
        approved = db.get(Artifact, review.approved_artifact_id) if review.approved_artifact_id else None
        if approved is None:
            raise ReviewNotReadyError("Approved review artifact not found.")

        floor_id = floor.id if floor is not None else review.project_floor_id
        existing = self._existing_risk_artifact(db, project_id, review.id, floor_id=floor_id)
        if existing is not None and not regenerate:
            metadata = existing.metadata_json or {}
            return FloorRiskEntry(
                floor_id=floor_id or review.id,
                floor_index=floor.floor_index if floor is not None else 0,
                review_id=review.id,
                artifact_id=existing.id,
                summary_text=str(metadata.get("summary_text") or ""),
                risk_overlay_url=artifacts.public_url(existing),
                legend=list(metadata.get("legend") or []),
                details=list(metadata.get("details") or []),
            )

        workspace = self._orchestrator.workspace_for_project(project_id, review.planner_run_id)
        suffix = str(floor_id) if floor_id is not None else str(review.id)
        output_path = f"{workspace.exports_dir}/risk_overlay_{suffix}.png"
        result = self._orchestrator.build_risk(
            review_bundle_path=bundle.storage_uri,
            review_approved_path=approved.storage_uri,
            output_path=output_path,
        )
        if not result.risk_overlay_path:
            label = floor.label if floor is not None else "floor"
            raise ValueError(f"Risk visualization could not be generated for {label}.")

        metadata_json = {
            "review_id": str(review.id),
            "summary_text": result.summary_text,
            "legend": list(result.legend),
            "details": list(result.details),
        }
        if floor_id is not None:
            metadata_json["floor_id"] = str(floor_id)
            metadata_json["floor_index"] = floor.floor_index if floor is not None else 0

        risk_artifact = artifacts.register(
            db,
            project_id=project_id,
            planner_run_id=review.planner_run_id,
            kind="risk_overlay",
            storage_uri=result.risk_overlay_path,
            mime_type="image/png",
            metadata_json=metadata_json,
        )
        if floor_id is not None:
            risk_artifact.project_floor_id = floor_id

        if self._events is not None and floor is None:
            self._events.record(
                db,
                event_name="risk_generated",
                project_id=project_id,
                properties={"review_id": str(review.id), "artifact_id": str(risk_artifact.id)},
            )

        return FloorRiskEntry(
            floor_id=floor_id or review.id,
            floor_index=floor.floor_index if floor is not None else 0,
            review_id=review.id,
            artifact_id=risk_artifact.id,
            summary_text=result.summary_text,
            risk_overlay_url=artifacts.public_url(risk_artifact),
            legend=list(result.legend),
            details=list(result.details),
        )

    def _existing_risk_artifact(
        self,
        db: Session,
        project_id: uuid.UUID,
        review_id: uuid.UUID,
        *,
        floor_id: uuid.UUID | None = None,
    ) -> Artifact | None:
        rows = (
            db.query(Artifact)
            .filter(Artifact.project_id == project_id, Artifact.kind == "risk_overlay")
            .order_by(Artifact.created_at.desc())
            .all()
        )
        for row in rows:
            metadata = row.metadata_json or {}
            if metadata.get("review_id") != str(review_id):
                continue
            if floor_id is not None and row.project_floor_id not in (None, floor_id):
                if metadata.get("floor_id") not in (None, str(floor_id)):
                    continue
            return row
        return None
