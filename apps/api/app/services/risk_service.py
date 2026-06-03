from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.schemas.risk import RiskResponse
from app.services.artifact_service import ArtifactService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.project_service import ProjectService
from app.services.review_service import ReviewService


class RiskService:
    def __init__(
        self,
        orchestrator: PlannerOrchestrator | None = None,
        project_service: ProjectService | None = None,
        review_service: ReviewService | None = None,
        event_service: EventService | None = None,
    ) -> None:
        self._orchestrator = orchestrator or PlannerOrchestrator()
        self._projects = project_service or ProjectService()
        self._reviews = review_service or ReviewService(orchestrator=self._orchestrator)
        self._events = event_service

    def generate(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
        regenerate: bool = False,
    ) -> RiskResponse:
        project = self._projects.get(db, project_id)
        review = self._reviews.latest_approved(db, project_id)
        bundle = self._reviews.review_bundle_for(db, review)
        approved = db.get(Artifact, review.approved_artifact_id) if review.approved_artifact_id else None
        if approved is None:
            raise ValueError("Approved review artifact not found.")

        existing = self._existing_risk_artifact(db, project_id, review.id)
        if existing is not None and not regenerate:
            self._projects.set_status(db, project, "diagnosed", current_step="risk")
            metadata = existing.metadata_json or {}
            return RiskResponse(
                status="ready",
                review_id=review.id,
                artifact_id=existing.id,
                summary_text=str(metadata.get("summary_text") or ""),
                risk_overlay_url=artifacts.public_url(existing),
                legend=list(metadata.get("legend") or []),
                details=list(metadata.get("details") or []),
            )

        workspace = self._orchestrator.workspace_for_project(project_id, review.planner_run_id)
        output_path = f"{workspace.exports_dir}/risk_overlay_{review.id}.png"
        result = self._orchestrator.build_risk(
            review_bundle_path=bundle.storage_uri,
            review_approved_path=approved.storage_uri,
            output_path=output_path,
        )

        risk_artifact = None
        if result.risk_overlay_path:
            risk_artifact = artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=review.planner_run_id,
                kind="risk_overlay",
                storage_uri=result.risk_overlay_path,
                mime_type="image/png",
                metadata_json={
                    "review_id": str(review.id),
                    "summary_text": result.summary_text,
                    "legend": list(result.legend),
                    "details": list(result.details),
                },
            )

        self._projects.set_status(db, project, "diagnosed", current_step="risk")
        if self._events is not None:
            self._events.record(
                db,
                event_name="risk_generated",
                project_id=project_id,
                properties={"review_id": str(review.id), "artifact_id": str(risk_artifact.id) if risk_artifact else None},
            )
        db.flush()

        return RiskResponse(
            status="ready",
            review_id=review.id,
            artifact_id=risk_artifact.id if risk_artifact else None,
            summary_text=result.summary_text,
            risk_overlay_url=artifacts.public_url(risk_artifact) if risk_artifact else None,
            legend=list(result.legend),
            details=list(result.details),
        )

    def _existing_risk_artifact(
        self,
        db: Session,
        project_id: uuid.UUID,
        review_id: uuid.UUID,
    ) -> Artifact | None:
        rows = (
            db.query(Artifact)
            .filter(Artifact.project_id == project_id, Artifact.kind == "risk_overlay")
            .order_by(Artifact.created_at.desc())
            .all()
        )
        for row in rows:
            if (row.metadata_json or {}).get("review_id") == str(review_id):
                return row
        return None
