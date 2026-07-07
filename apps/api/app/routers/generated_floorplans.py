from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.deps import (
    get_artifact_service,
    get_db_session,
    get_floor_batch_service,
    get_floor_service,
    get_generated_floorplan_service,
    get_storage,
    require_project_context_access,
)
from app.db.models.projects import Project
from app.schemas.generated_floorplans import (
    GeneratedFloorplanSearchRequest,
    GeneratedFloorplanSearchResponse,
)
from app.schemas.uploads import FloorplanUploadResponse
from app.services.artifact_service import ArtifactService
from app.services.floor_batch_service import FloorBatchService
from app.services.floor_service import FloorService, FloorSourceError
from app.services.generated_floorplan_service import (
    GeneratedFloorplanCandidateError,
    GeneratedFloorplanService,
    GeneratedFloorplanUnavailableError,
)

router = APIRouter(prefix="/projects", tags=["generated-floorplans"])


@router.post(
    "/{project_id}/floors/{floor_id}/generated-floorplans",
    response_model=GeneratedFloorplanSearchResponse,
)
def search_generated_floorplan_candidates(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    body: GeneratedFloorplanSearchRequest,
    db: Session = Depends(get_db_session),
    floors: FloorService = Depends(get_floor_service),
    generated: GeneratedFloorplanService = Depends(get_generated_floorplan_service),
    project: Project = Depends(require_project_context_access),
) -> GeneratedFloorplanSearchResponse:
    floor = floors.get_floor(db, project_id, floor_id)
    try:
        response = generated.search_candidates(
            db,
            project=project,
            floor=floor,
            body=body,
        )
        db.commit()
        return response
    except FloorSourceError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except GeneratedFloorplanUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Floor plan search failed: {exc}",
        ) from exc


@router.post(
    "/{project_id}/floors/{floor_id}/generated-floorplans/{candidate_id}/select",
    response_model=FloorplanUploadResponse,
)
def select_generated_floorplan_candidate(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    candidate_id: uuid.UUID,
    db: Session = Depends(get_db_session),
    floors: FloorService = Depends(get_floor_service),
    generated: GeneratedFloorplanService = Depends(get_generated_floorplan_service),
    batch: FloorBatchService = Depends(get_floor_batch_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
    storage=Depends(get_storage),
    project: Project = Depends(require_project_context_access),
) -> FloorplanUploadResponse:
    floor = floors.get_floor(db, project_id, floor_id)
    try:
        response = generated.select_candidate(
            db,
            project=project,
            floor=floor,
            candidate_id=candidate_id,
            artifacts=artifacts,
        )
        db.commit()
        if len(floors.list_floors(db, project_id)) == 1:
            batch.maybe_auto_process_single_floor(db, project_id=project_id, storage=storage, artifacts=artifacts)
            db.commit()
        return response
    except FloorSourceError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except GeneratedFloorplanCandidateError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except GeneratedFloorplanUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
