from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import get_artifact_service, get_db_session, get_review_service
from app.schemas.reviews import ReviewResponse, ReviewUpdateRequest
from app.services.project_service import ProjectNotFoundError
from app.services.review_service import ReviewApprovalBlockedError, ReviewNotReadyError, ReviewService

router = APIRouter(prefix="/projects", tags=["reviews"])


@router.get("/{project_id}/review", response_model=ReviewResponse)
def load_review(
    project_id: UUID,
    db: Session = Depends(get_db_session),
    reviews: ReviewService = Depends(get_review_service),
    artifacts=Depends(get_artifact_service),
) -> ReviewResponse:
    try:
        response = reviews.load(db, project_id=project_id, artifacts=artifacts)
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
            electric_board_json=body.electric_board_json,
            struct_patch_json=body.struct_patch_json,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.post("/{project_id}/review/approve", response_model=ReviewResponse)
def approve_review(
    project_id: UUID,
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
