from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.db.models.proposal import Proposal
from app.schemas.proposals import ProposalCard, ProposalListResponse, ProposalSelectionResponse
from app.services.artifact_service import ArtifactService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.project_service import ProjectService
from app.services.review_service import ReviewNotReadyError, ReviewService


SECURITY_LEVELS = ("basic", "recommended", "maximum")
PLANNER_SECURITY_CODES = {
    "basic": "min",
    "recommended": "optimal",
    "maximum": "max",
}
PROPOSAL_LABELS = {
    "basic": "Basic",
    "recommended": "Recommended",
    "maximum": "Maximum",
}
POSITIONING_TEXT = {
    "basic": "Essential coverage for the most important access points.",
    "recommended": "Balanced coverage for everyday residential protection.",
    "maximum": "Expanded coverage for higher confidence across the property.",
}


class ProposalGenerationError(Exception):
    pass


class ProposalSelectionError(Exception):
    pass


class ProposalService:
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
        security_levels: list[str] | None = None,
    ) -> ProposalListResponse:
        project = self._projects.get(db, project_id)
        review = self._reviews.latest_approved(db, project_id)
        bundle = self._reviews.review_bundle_for(db, review)
        approved = db.get(Artifact, review.approved_artifact_id) if review.approved_artifact_id else None
        if approved is None:
            raise ProposalGenerationError("Approved review artifact not found.")

        levels = self._requested_levels(security_levels)
        if self._events is not None:
            self._events.record(
                db,
                event_name="proposal_generation_started",
                project_id=project_id,
                properties={"review_id": str(review.id), "security_levels": list(levels)},
            )

        workspace = self._orchestrator.workspace_for_project(project_id, review.planner_run_id)
        ready_count = 0
        for level in levels:
            existing = self._existing_ready_proposal(db, project_id, review.id, level)
            if existing is not None:
                ready_count += 1
                continue

            proposal = Proposal(
                project_id=project_id,
                planner_run_id=review.planner_run_id,
                review_id=review.id,
                security_level=level,
                planner_security_code=PLANNER_SECURITY_CODES[level],
                status="generating",
                device_counts_json={},
                devices_json=[],
            )
            db.add(proposal)
            db.flush()

            try:
                result = self._orchestrator.build_proposal(
                    workspace=workspace,
                    review_bundle_path=bundle.storage_uri,
                    review_approved_path=approved.storage_uri,
                    security_level=PLANNER_SECURITY_CODES[level],
                )
            except Exception as exc:
                proposal.status = "failed"
                proposal.error_message = str(exc)
                self._record_event(
                    db,
                    "proposal_generation_failed",
                    project_id=project_id,
                    proposal_id=proposal.id,
                    security_level=level,
                    error_message=str(exc),
                )
                db.flush()
                continue

            proposal.summary_text = result.proposal_summary
            proposal.devices_json = list(result.devices)
            proposal.device_counts_json = dict(result.counts_by_type)
            proposal.total_devices = sum(result.counts_by_type.values()) or len(result.devices)
            proposal.grid_h = result.grid_h
            proposal.grid_w = result.grid_w
            proposal.status = "ready"

            if result.overlay_path:
                overlay = artifacts.register(
                    db,
                    project_id=project_id,
                    planner_run_id=review.planner_run_id,
                    kind="proposal_overlay",
                    storage_uri=result.overlay_path,
                    mime_type="image/png",
                    metadata_json={"proposal_id": str(proposal.id), "security_level": level},
                )
                proposal.overlay_artifact_id = overlay.id
            if result.proposal_path:
                proposal_artifact = artifacts.register(
                    db,
                    project_id=project_id,
                    planner_run_id=review.planner_run_id,
                    kind="proposal_json",
                    storage_uri=result.proposal_path,
                    mime_type="application/json",
                    metadata_json={"proposal_id": str(proposal.id), "security_level": level},
                )
                proposal.proposal_artifact_id = proposal_artifact.id
            if result.report_path:
                report = artifacts.register(
                    db,
                    project_id=project_id,
                    planner_run_id=review.planner_run_id,
                    kind="proposal_report",
                    storage_uri=result.report_path,
                    mime_type="application/json",
                    metadata_json={"proposal_id": str(proposal.id), "security_level": level},
                )
                proposal.report_artifact_id = report.id

            ready_count += 1
            self._record_event(
                db,
                "proposal_generated",
                project_id=project_id,
                proposal_id=proposal.id,
                security_level=level,
            )
            db.flush()

        if ready_count:
            self._projects.set_status(db, project, "proposal_ready", current_step="proposals")
        db.flush()
        return self.list_ready(db, project_id=project_id, artifacts=artifacts)

    def list_ready(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
    ) -> ProposalListResponse:
        project = self._projects.get(db, project_id)
        try:
            review = self._reviews.latest_approved(db, project_id)
        except ReviewNotReadyError:
            return ProposalListResponse(project_id=project_id, proposals=[])

        proposals = (
            db.query(Proposal)
            .filter(
                Proposal.project_id == project_id,
                Proposal.review_id == review.id,
                Proposal.status == "ready",
            )
            .order_by(Proposal.created_at.desc())
            .all()
        )
        proposals_by_level = self._one_proposal_per_level(proposals, project.selected_proposal_id)
        ordered_proposals = [
            proposals_by_level[level]
            for level in SECURITY_LEVELS
            if level in proposals_by_level
        ]
        return ProposalListResponse(
            project_id=project_id,
            proposals=[
                self._card(db, proposal, artifacts, project.selected_proposal_id)
                for proposal in ordered_proposals
            ],
        )

    def select(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        proposal_id: uuid.UUID,
    ) -> ProposalSelectionResponse:
        project = self._projects.get(db, project_id)
        proposal = db.get(Proposal, proposal_id)
        if proposal is None or proposal.project_id != project_id:
            raise ProposalSelectionError("Proposal not found for project.")
        if proposal.status != "ready":
            raise ProposalSelectionError("Only ready proposals can be selected.")

        project.selected_proposal_id = proposal.id
        project.selected_security_level = proposal.security_level
        project.status = "proposal_ready"
        project.current_step = "proposals"
        self._record_event(
            db,
            "proposal_level_selected",
            project_id=project_id,
            proposal_id=proposal.id,
            security_level=proposal.security_level,
        )
        db.flush()
        return ProposalSelectionResponse(
            project_id=project_id,
            selected_proposal_id=proposal.id,
            selected_security_level=proposal.security_level,
        )

    def _requested_levels(self, security_levels: list[str] | None) -> tuple[str, ...]:
        levels = tuple(security_levels or SECURITY_LEVELS)
        invalid = [level for level in levels if level not in SECURITY_LEVELS]
        if invalid:
            raise ProposalGenerationError(f"Unsupported security level: {', '.join(invalid)}")
        return levels

    def _existing_ready_proposal(
        self,
        db: Session,
        project_id: uuid.UUID,
        review_id: uuid.UUID,
        security_level: str,
    ) -> Proposal | None:
        return (
            db.query(Proposal)
            .filter(
                Proposal.project_id == project_id,
                Proposal.review_id == review_id,
                Proposal.security_level == security_level,
                Proposal.status == "ready",
            )
            .order_by(Proposal.created_at.desc())
            .first()
        )

    def _one_proposal_per_level(
        self,
        proposals: list[Proposal],
        selected_proposal_id: uuid.UUID | None,
    ) -> dict[str, Proposal]:
        proposals_by_level: dict[str, Proposal] = {}
        for proposal in proposals:
            if proposal.security_level not in SECURITY_LEVELS:
                continue
            if proposal.security_level not in proposals_by_level or proposal.id == selected_proposal_id:
                proposals_by_level[proposal.security_level] = proposal
        return proposals_by_level

    def _card(
        self,
        db: Session,
        proposal: Proposal,
        artifacts: ArtifactService,
        selected_proposal_id: uuid.UUID | None,
    ) -> ProposalCard:
        overlay = db.get(Artifact, proposal.overlay_artifact_id) if proposal.overlay_artifact_id else None
        return ProposalCard(
            proposal_id=proposal.id,
            security_level=proposal.security_level,
            label=PROPOSAL_LABELS[proposal.security_level],
            status=proposal.status,
            summary_text=proposal.summary_text,
            positioning_text=POSITIONING_TEXT[proposal.security_level],
            simple_explanation=self._simple_explanation(proposal),
            device_counts=proposal.device_counts_json or {},
            devices=proposal.devices_json or [],
            total_devices=proposal.total_devices,
            grid_h=proposal.grid_h,
            grid_w=proposal.grid_w,
            overlay_url=artifacts.public_url(overlay) if overlay else None,
            is_recommended=proposal.security_level == "recommended",
            is_selected=selected_proposal_id == proposal.id,
        )

    def _simple_explanation(self, proposal: Proposal) -> str:
        if proposal.security_level == "recommended":
            return "Recommended balances device count and coverage."
        if proposal.security_level == "maximum":
            return "Maximum adds more devices for broader coverage."
        return "Basic keeps the plan focused on essential devices."

    def _record_event(self, db: Session, event_name: str, *, project_id: uuid.UUID, **properties) -> None:
        if self._events is None:
            return
        self._events.record(
            db,
            event_name=event_name,
            project_id=project_id,
            properties={key: str(value) for key, value in properties.items()},
        )
