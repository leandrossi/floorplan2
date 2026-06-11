from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.models.projects import Project
from app.deps import get_artifact_service, get_db_session, get_review_service, require_project_context_access
from app.schemas.reviews import ReviewResponse, ReviewUpdateRequest
from app.services.project_service import ProjectNotFoundError
from app.services.review_service import (
    ReviewApprovalBlockedError,
    ReviewConflictError,
    ReviewNotReadyError,
    ReviewService,
)

router = APIRouter(prefix="/projects", tags=["reviews"])


@router.get("/{project_id}/review", response_model=ReviewResponse)
def load_review(
    project_id: UUID,
    stage: str | None = Query(default=None),
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    reviews: ReviewService = Depends(get_review_service),
    artifacts=Depends(get_artifact_service),
) -> ReviewResponse:
    try:
        response = reviews.load(db, project_id=project_id, artifacts=artifacts, stage=stage)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.patch("/{project_id}/review", response_model=ReviewResponse)
def autosave_review(
    project_id: UUID,
    body: ReviewUpdateRequest,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    reviews: ReviewService = Depends(get_review_service),
    artifacts=Depends(get_artifact_service),
) -> ReviewResponse:
    try:
        response = reviews.autosave(
            db,
            project_id=project_id,
            artifacts=artifacts,
            main_entry_json=body.main_entry_json,
            alarm_panel_location_json=body.alarm_panel_location_json,
            electric_board_json=body.electric_board_json,
            alarm_panel_criteria_json=body.alarm_panel_criteria_json,
            room_names_json=body.room_names_json,
            current_step=body.current_step,
            struct_patch_json=body.struct_patch_json,
            updated_fields=body.model_fields_set,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ReviewConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.post("/{project_id}/review/approve", response_model=ReviewResponse)
def approve_review(
    project_id: UUID,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    reviews: ReviewService = Depends(get_review_service),
    artifacts=Depends(get_artifact_service),
) -> ReviewResponse:
    try:
        response = reviews.approve(db, project_id=project_id, artifacts=artifacts)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewApprovalBlockedError as exc:
        raise HTTPException(status_code=409, detail=exc.validation.model_dump()) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response
