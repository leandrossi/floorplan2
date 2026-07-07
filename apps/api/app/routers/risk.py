from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.models.projects import Project
from app.deps import get_artifact_service, get_db_session, get_risk_service, require_project_context_access
from app.schemas.risk import FloorRiskEntry, RiskResponse
from app.services.project_service import ProjectNotFoundError
from app.services.review_service import ReviewNotReadyError
from app.services.risk_service import RiskService

router = APIRouter(prefix="/projects", tags=["risk"])


@router.post("/{project_id}/risk", response_model=RiskResponse)
def generate_risk(
    project_id: UUID,
    regenerate: bool = Query(default=False),
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    risks: RiskService = Depends(get_risk_service),
    artifacts=Depends(get_artifact_service),
) -> RiskResponse:
    try:
        response = risks.generate(db, project_id=project_id, artifacts=artifacts, regenerate=regenerate)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ReviewNotReadyError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.get("/{project_id}/floors/{floor_id}/risk", response_model=FloorRiskEntry)
def get_floor_risk(
    project_id: UUID,
    floor_id: UUID,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    risks: RiskService = Depends(get_risk_service),
    artifacts=Depends(get_artifact_service),
) -> FloorRiskEntry:
    try:
        response = risks.get_for_floor(
            db,
            project_id=project_id,
            floor_id=floor_id,
            artifacts=artifacts,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ReviewNotReadyError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return response
