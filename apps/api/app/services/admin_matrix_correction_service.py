from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models.checkout import Order
from app.db.models.planner_run import PlannerRun
from app.db.models.projects import Project
from app.db.models.proposal import Proposal
from app.db.models.review import Review
from app.schemas.admin import (
    AdminOrderFloorplansResponse,
    AdminOrderMatrixCorrectRequest,
    AdminOrderMatrixCorrectResponse,
    AdminOrderMatrixResponse,
    AdminOrderPriceRevisionResponse,
)
from app.services.admin_service import AdminNotFoundError, AdminService
from app.services.artifact_service import ArtifactService
from app.services.drawn_floorplan_service import DrawnFloorplanNotFoundError, DrawnFloorplanService
from app.services.event_service import EventService
from app.services.pricing_service import PricingService
from app.services.proposal_service import ProposalService
from app.services.review_service import ReviewApprovalBlockedError, ReviewNotReadyError, ReviewService
from app.services.risk_service import RiskService

EDITABLE_FULFILLMENT_STATUSES = {"new", "processing"}


class AdminMatrixCorrectionError(Exception):
    pass


class AdminMatrixCorrectionBlockedError(Exception):
    def __init__(self, *, reason: str, validation: dict | None = None) -> None:
        self.reason = reason
        self.validation = validation
        super().__init__(reason)


class AdminMatrixCorrectionService:
    def __init__(
        self,
        admin_service: AdminService,
        review_service: ReviewService,
        risk_service: RiskService,
        proposal_service: ProposalService,
        pricing_service: PricingService,
        drawn_service: DrawnFloorplanService,
        event_service: EventService | None = None,
    ) -> None:
        self._admin = admin_service
        self._reviews = review_service
        self._risk = risk_service
        self._proposals = proposal_service
        self._pricing = pricing_service
        self._drawn = drawn_service
        self._events = event_service

    def get_matrix(self, db: Session, order_id: uuid.UUID, *, artifacts: ArtifactService) -> AdminOrderMatrixResponse:
        order = self._order(db, order_id)
        can_edit, blocked_reason = self._edit_gate(order)
        pipeline, run = self._pipeline_and_run(db, order)
        approved = self._approved_review(db, order.project_id)
        bundle = self._reviews.review_bundle_for(db, approved)
        payload = self._reviews._load_review_bundle_payload(bundle) or {}
        struct = payload.get("struct")
        rooms = payload.get("rooms")
        rooms_inferred = payload.get("rooms_inferred")
        grid_shape = payload.get("grid_shape")
        preview = self._admin._matrix_preview_artifact(db, approved)  # noqa: SLF001
        alarm_panel = (
            approved.alarm_panel_location_json
            if approved.alarm_panel_location_json is not None
            else approved.electric_board_json
        )
        raw_struct = struct if isinstance(struct, list) else []
        return AdminOrderMatrixResponse(
            order_id=order.id,
            pipeline=pipeline,
            can_edit=can_edit,
            edit_blocked_reason=blocked_reason,
            struct=[[int(cell) for cell in row] for row in raw_struct if isinstance(row, list)],
            rooms=rooms if isinstance(rooms, list) else None,
            rooms_inferred=rooms_inferred if isinstance(rooms_inferred, list) else None,
            grid_shape=grid_shape if isinstance(grid_shape, list) else None,
            struct_patch_json=approved.struct_patch_json or [],
            main_entry_json=approved.main_entry_json,
            alarm_panel_location_json=alarm_panel,
            validation=approved.validation_json,
            matrix_preview_url=artifacts.public_url(preview) if preview else None,
            planner_run_id=run.id if run else approved.planner_run_id,
        )

    def correct_matrix(
        self,
        db: Session,
        order_id: uuid.UUID,
        body: AdminOrderMatrixCorrectRequest,
        *,
        artifacts: ArtifactService,
        actor_identifier: str,
    ) -> AdminOrderMatrixCorrectResponse:
        order = self._order(db, order_id)
        can_edit, blocked_reason = self._edit_gate(order)
        if not can_edit:
            raise AdminMatrixCorrectionBlockedError(reason=blocked_reason or "Matrix edits are blocked for this order.")

        project = db.get(Project, order.project_id)
        if project is None:
            raise AdminNotFoundError("Project not found.")

        paid_proposal = db.get(Proposal, order.proposal_id)
        if paid_proposal is None:
            raise AdminMatrixCorrectionError("Order proposal not found.")

        security_level = paid_proposal.security_level
        original_project_status = project.status
        original_project_step = project.current_step
        approved_before = self._approved_review(db, order.project_id)
        paid_total_cents = order.total_cents

        pipeline, run = self._pipeline_and_run(db, order)
        if body.pipeline != pipeline:
            raise AdminMatrixCorrectionError(f"Expected pipeline '{pipeline}' for this order.")

        marker_payload = self._marker_payload(approved_before)

        try:
            if pipeline == "drawn":
                if body.struct is None:
                    raise AdminMatrixCorrectionError("struct is required for drawn floorplans.")
                try:
                    self._drawn.save_grid(db, project_id=order.project_id, struct=body.struct, artifacts=artifacts)
                except DrawnFloorplanNotFoundError as exc:
                    raise AdminMatrixCorrectionError(str(exc)) from exc
            else:
                if body.struct_patch_json is None:
                    raise AdminMatrixCorrectionError("struct_patch_json is required for detected floorplans.")
                self._reviews.autosave(
                    db,
                    project_id=order.project_id,
                    artifacts=artifacts,
                    struct_patch_json=body.struct_patch_json,
                    main_entry_json=marker_payload["main_entry_json"],
                    alarm_panel_location_json=marker_payload["alarm_panel_location_json"],
                    electric_board_json=marker_payload["electric_board_json"],
                    room_names_json=marker_payload["room_names_json"],
                    current_step="alarm-panel-location",
                    updated_fields={
                        "struct_patch_json",
                        "main_entry_json",
                        "alarm_panel_location_json",
                        "electric_board_json",
                        "room_names_json",
                    },
                )

            try:
                self._reviews.approve(db, project_id=order.project_id, artifacts=artifacts)
            except ReviewApprovalBlockedError as exc:
                raise AdminMatrixCorrectionBlockedError(
                    reason="Review approval is blocked by validation errors.",
                    validation=exc.validation.model_dump(),
                ) from exc

            self._risk.generate(db, project_id=order.project_id, artifacts=artifacts, regenerate=True)
            self._proposals.generate(
                db,
                project_id=order.project_id,
                artifacts=artifacts,
                security_levels=[security_level],
            )

            approved_after = self._reviews.latest_approved(db, order.project_id)
            new_proposal = (
                db.query(Proposal)
                .filter(
                    Proposal.project_id == order.project_id,
                    Proposal.review_id == approved_after.id,
                    Proposal.security_level == security_level,
                    Proposal.status == "ready",
                )
                .order_by(Proposal.created_at.desc())
                .first()
            )
            if new_proposal is None:
                raise AdminMatrixCorrectionError("Regenerated proposal is not ready.")

            self._proposals.select(db, project_id=order.project_id, proposal_id=new_proposal.id)
            snapshot = self._pricing.create_snapshot(
                db,
                project_id=order.project_id,
                proposal_id=new_proposal.id,
                currency=order.currency,
            )

            now = datetime.now(timezone.utc)
            order.active_kit_price_snapshot_id = snapshot.kit_price_snapshot_id
            order.active_proposal_id = new_proposal.id
            order.price_revision_status = "price_adjusted"
            order.revised_total_cents = snapshot.total_cents
            order.revised_at = now
            order.revised_by = actor_identifier

            project.status = original_project_status
            project.current_step = original_project_step

            if self._events is not None:
                self._events.record(
                    db,
                    event_name="admin_order_matrix_corrected",
                    project_id=order.project_id,
                    properties={
                        "order_id": str(order.id),
                        "actor": actor_identifier,
                        "previous_review_id": str(approved_before.id),
                        "review_id": str(approved_after.id),
                        "paid_total_cents": paid_total_cents,
                        "revised_total_cents": snapshot.total_cents,
                        "price_delta_cents": snapshot.total_cents - paid_total_cents,
                        "proposal_id": str(new_proposal.id),
                        "kit_price_snapshot_id": str(snapshot.kit_price_snapshot_id),
                    },
                )

            db.flush()
            floorplans = self._admin._order_floorplans(db, order)  # noqa: SLF001
            line_items = self._admin._line_items(db, snapshot.kit_price_snapshot_id)  # noqa: SLF001
            return AdminOrderMatrixCorrectResponse(
                floorplans=floorplans,
                price=self._price_revision(order, line_items, currency=order.currency),
            )
        except (ReviewNotReadyError, AdminMatrixCorrectionError):
            project.status = original_project_status
            project.current_step = original_project_step
            db.flush()
            raise

    def _order(self, db: Session, order_id: uuid.UUID) -> Order:
        order = db.get(Order, order_id)
        if order is None:
            raise AdminNotFoundError("Order not found.")
        return order

    def _edit_gate(self, order: Order) -> tuple[bool, str | None]:
        if order.payment_status != "paid":
            return False, "Only paid orders can be corrected from admin."
        if order.fulfillment_status not in EDITABLE_FULFILLMENT_STATUSES:
            return False, f"Fulfillment status '{order.fulfillment_status}' blocks matrix edits."
        return True, None

    def _approved_review(self, db: Session, project_id: uuid.UUID) -> Review:
        return self._reviews.latest_approved(db, project_id)

    def _pipeline_and_run(self, db: Session, order: Order) -> tuple[str, PlannerRun | None]:
        proposal = db.get(Proposal, order.active_proposal_id or order.proposal_id)
        run = db.get(PlannerRun, proposal.planner_run_id) if proposal else None
        pipeline = "drawn" if run is not None and run.pipeline_version == "drawn" else "detected"
        return pipeline, run

    def _marker_payload(self, review: Review) -> dict:
        alarm_panel = (
            review.alarm_panel_location_json
            if review.alarm_panel_location_json is not None
            else review.electric_board_json
        )
        return {
            "main_entry_json": review.main_entry_json,
            "alarm_panel_location_json": alarm_panel,
            "electric_board_json": alarm_panel,
            "room_names_json": review.room_names_json,
        }

    def _price_revision(self, order: Order, line_items, *, currency: str) -> AdminOrderPriceRevisionResponse:
        revised_total = order.revised_total_cents or order.total_cents
        return AdminOrderPriceRevisionResponse(
            price_revision_status=order.price_revision_status,
            paid_total_cents=order.total_cents,
            revised_total_cents=revised_total,
            price_delta_cents=revised_total - order.total_cents,
            currency=currency,
            line_items=line_items,
        )
