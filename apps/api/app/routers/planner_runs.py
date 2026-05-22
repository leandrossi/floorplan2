from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api_responses import build_planner_run_response
from app.deps import (
    get_artifact_service,
    get_db_session,
    get_planner_run_service,
    get_storage,
)
from app.schemas.planner_runs import PlannerRunCreateRequest, PlannerRunResponse
from app.services.planner_run_service import (
    InvalidUploadForRunError,
    PlannerRunNotFoundError,
    PlannerRunService,
)
from app.services.project_service import ProjectNotFoundError, ProjectService

router = APIRouter(tags=["planner-runs"])


@router.post(
    "/projects/{project_id}/planner-runs",
    response_model=PlannerRunResponse,
    status_code=201,
)
def start_planner_run(
    project_id: UUID,
    body: PlannerRunCreateRequest,
    db: Session = Depends(get_db_session),
    runs: PlannerRunService = Depends(get_planner_run_service),
    storage=Depends(get_storage),
    artifacts=Depends(get_artifact_service),
) -> PlannerRunResponse:
    try:
        run = runs.create_and_execute(
            db,
            project_id=project_id,
            floorplan_upload_id=body.floorplan_upload_id,
            storage=storage,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidUploadForRunError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db.commit()
    rows = artifacts.list_for_run(db, run.id)
    return build_planner_run_response(run, rows, artifacts)


@router.get("/planner-runs/{planner_run_id}", response_model=PlannerRunResponse)
def get_planner_run(
    planner_run_id: UUID,
    db: Session = Depends(get_db_session),
    runs: PlannerRunService = Depends(get_planner_run_service),
    artifacts=Depends(get_artifact_service),
) -> PlannerRunResponse:
    try:
        run = runs.get(db, planner_run_id)
    except PlannerRunNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    rows = artifacts.list_for_run(db, run.id)
    return build_planner_run_response(run, rows, artifacts)
