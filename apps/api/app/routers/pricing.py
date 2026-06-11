from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models.projects import Project
from app.deps import get_db_session, get_pricing_service, require_project_context_access
from app.schemas.pricing import KitPriceSnapshotCreateRequest, KitPriceSnapshotResponse
from app.services.pricing_service import PriceSnapshotNotFoundError, PricingError, PricingService
from app.services.project_service import ProjectNotFoundError

router = APIRouter(tags=["pricing"])


@router.post("/projects/{project_id}/kit-price-snapshots", response_model=KitPriceSnapshotResponse)
def create_kit_price_snapshot(
    project_id: UUID,
    body: KitPriceSnapshotCreateRequest,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    pricing: PricingService = Depends(get_pricing_service),
) -> KitPriceSnapshotResponse:
    try:
        response = pricing.create_snapshot(
            db,
            project_id=project_id,
            proposal_id=body.proposal_id,
            currency=body.currency,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PricingError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.get("/kit-price-snapshots/{snapshot_id}", response_model=KitPriceSnapshotResponse)
def get_kit_price_snapshot(
    snapshot_id: UUID,
    db: Session = Depends(get_db_session),
    pricing: PricingService = Depends(get_pricing_service),
) -> KitPriceSnapshotResponse:
    try:
        response = pricing.get_snapshot(db, snapshot_id)
    except PriceSnapshotNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    db.commit()
    return response
