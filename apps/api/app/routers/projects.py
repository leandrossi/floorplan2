from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api_responses import build_project_response
from app.deps import get_artifact_service, get_db_session, get_project_service
from app.schemas.projects import ProjectCreateRequest, ProjectResponse, QualificationUpdateRequest
from app.services.project_service import ProjectNotFoundError, ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(
    body: ProjectCreateRequest,
    db: Session = Depends(get_db_session),
    projects: ProjectService = Depends(get_project_service),
    artifacts=Depends(get_artifact_service),
) -> ProjectResponse:
    project = projects.create_self_serve(
        db,
        entry_context=body.entry_context,
        customer_id=body.customer_id,
        property_id=body.property_id,
    )
    db.commit()
    return build_project_response(db, project, artifacts=artifacts)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    db: Session = Depends(get_db_session),
    projects: ProjectService = Depends(get_project_service),
    artifacts=Depends(get_artifact_service),
) -> ProjectResponse:
    try:
        project = projects.get(db, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    upload = projects.latest_upload(db, project_id)
    run = projects.latest_planner_run(db, project_id)
    return build_project_response(
        db,
        project,
        artifacts=artifacts,
        active_upload=upload,
        latest_run=run,
    )


@router.patch("/{project_id}/qualification", response_model=ProjectResponse)
def update_qualification(
    project_id: UUID,
    body: QualificationUpdateRequest,
    db: Session = Depends(get_db_session),
    projects: ProjectService = Depends(get_project_service),
    artifacts=Depends(get_artifact_service),
) -> ProjectResponse:
    try:
        project, prop = projects.save_qualification(
            db,
            project_id,
            property_type=body.property_type,
            occupancy_type=body.occupancy_type,
            objective=body.objective,
            city_area=body.city_area,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    db.commit()
    return build_project_response(db, project, artifacts=artifacts, prop=prop)
