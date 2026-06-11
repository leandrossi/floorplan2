from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.api_responses import build_planner_run_response
from app.db.models.projects import Project
from app.deps import (
    AuthenticatedActor,
    ensure_project_context_access,
    get_artifact_service,
    get_db_session,
    get_optional_authenticated_actor,
    get_planner_run_service,
    get_project_service,
    get_storage,
    require_project_context_access,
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
    _project: Project = Depends(require_project_context_access),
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
    actor: AuthenticatedActor | None = Depends(get_optional_authenticated_actor),
    x_entry_context: str | None = Header(default=None, alias="X-Entry-Context"),
    db: Session = Depends(get_db_session),
    runs: PlannerRunService = Depends(get_planner_run_service),
    projects: ProjectService = Depends(get_project_service),
    artifacts=Depends(get_artifact_service),
) -> PlannerRunResponse:
    try:
        run = runs.get(db, planner_run_id)
        project = projects.get(db, run.project_id)
        ensure_project_context_access(project, actor, x_entry_context)
    except PlannerRunNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    rows = artifacts.list_for_run(db, run.id)
    return build_planner_run_response(run, rows, artifacts)
