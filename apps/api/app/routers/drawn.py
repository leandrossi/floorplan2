from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models.projects import Project
from app.deps import get_artifact_service, get_db_session, get_drawn_floorplan_service, require_project_context_access
from app.schemas.drawn import DrawnFloorplanCreateRequest, DrawnFloorplanGridRequest, DrawnFloorplanGridResponse
from app.schemas.projects import ProjectResponse
from app.services.drawn_floorplan_service import (
    DrawnFloorplanNotFoundError,
    DrawnFloorplanValidationError,
)
from app.services.project_service import ProjectNotFoundError

router = APIRouter(prefix="/projects", tags=["drawn-floorplan"])


@router.post("/{project_id}/drawn-floorplan", response_model=ProjectResponse)
def create_drawn_floorplan(
    project_id: UUID,
    body: DrawnFloorplanCreateRequest,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    drawn=Depends(get_drawn_floorplan_service),
    artifacts=Depends(get_artifact_service),
) -> ProjectResponse:
    try:
        response = drawn.create_blank(
            db,
            project_id=project_id,
            canvas_preset=body.canvas_preset,
            artifacts=artifacts,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    db.commit()
    return response


@router.put("/{project_id}/drawn-floorplan/grid", response_model=DrawnFloorplanGridResponse)
def save_drawn_floorplan_grid(
    project_id: UUID,
    body: DrawnFloorplanGridRequest,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    drawn=Depends(get_drawn_floorplan_service),
    artifacts=Depends(get_artifact_service),
) -> DrawnFloorplanGridResponse:
    try:
        response = drawn.save_grid(
            db,
            project_id=project_id,
            struct=body.struct,
            artifacts=artifacts,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DrawnFloorplanNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DrawnFloorplanValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.commit()
    return response
