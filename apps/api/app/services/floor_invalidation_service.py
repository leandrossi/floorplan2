from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models.pricing import KitPriceSnapshot
from app.db.models.projects import Project
from app.db.models.proposal import Proposal
from app.db.models.review import Review


class FloorInvalidationService:
    """Invalidate project-level downstream state after floor reprocessing."""

    def invalidate_project_downstream(self, db: Session, project: Project) -> None:
        project.selected_proposal_id = None
        project.selected_security_level = None

        db.query(Proposal).filter(
            Proposal.project_id == project.id,
            Proposal.status.in_(("ready", "generating", "failed")),
        ).update({"status": "stale"}, synchronize_session=False)

        db.query(KitPriceSnapshot).filter(
            KitPriceSnapshot.project_id == project.id,
        ).update({"status": "stale"}, synchronize_session=False)

        db.query(Review).filter(
            Review.project_id == project.id,
            Review.status == "approved",
        ).update({"status": "superseded"}, synchronize_session=False)

        if project.status in ("diagnosed", "proposal_ready", "priced", "checkout_started"):
            project.status = "review"
            project.current_step = "review"

    def mark_floor_stale_reviews(self, db: Session, *, project_id: uuid.UUID, floor_id: uuid.UUID) -> None:
        db.query(Review).filter(
            Review.project_id == project_id,
            Review.project_floor_id == floor_id,
            Review.status.in_(("draft", "approved")),
        ).update({"status": "superseded"}, synchronize_session=False)
