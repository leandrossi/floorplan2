from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api_responses import build_floor_response, build_project_response
from app.deps import (
    get_artifact_service,
    get_db_session,
    get_drawn_floorplan_service,
    get_floor_batch_service,
    get_floor_service,
    get_review_service,
    get_storage,
    get_upload_service,
    require_project_context_access,
)
from app.db.models.projects import Project
from app.schemas.drawn import DrawnFloorplanCreateRequest, DrawnFloorplanGridRequest, DrawnFloorplanGridResponse
from app.schemas.floors import FloorsSetupRequest, FloorsSetupResponse, GlobalSourceRequest, TemplateSelectRequest
from app.schemas.projects import ProjectFloorResponse, ProjectResponse
from app.schemas.reviews import ReviewResponse, ReviewUpdateRequest
from app.schemas.uploads import FloorplanUploadResponse
from app.services.artifact_service import ArtifactService
from app.services.drawn_floorplan_service import (
    DrawnFloorplanNotFoundError,
    DrawnFloorplanValidationError,
)
from app.services.floor_batch_service import FloorBatchService
from app.services.floor_service import FloorCountError, FloorLockedError, FloorService, FloorSourceError, FloorsNotReadyError
from app.services.project_service import ProjectNotFoundError
from app.services.review_service import (
    ReviewApprovalBlockedError,
    ReviewConflictError,
    ReviewNotReadyError,
    ReviewService,
)
from app.services.upload_service import UploadService, UploadValidationError

router = APIRouter(prefix="/projects", tags=["floors"])


def _floors_setup_response(db: Session, project: Project, artifacts: ArtifactService) -> FloorsSetupResponse:
    floors = FloorService().list_floors(db, project.id)
    return FloorsSetupResponse(
        floor_count=len(floors) if floors else 1,
        global_source_type=project.global_source_type,
        main_floor_index=project.main_floor_index,
        floors=[build_floor_response(db, floor, artifacts=artifacts) for floor in floors],
    )


@router.put("/{project_id}/floors", response_model=FloorsSetupResponse)
def setup_floors(
    project_id: uuid.UUID,
    body: FloorsSetupRequest,
    db: Session = Depends(get_db_session),
    floors: FloorService = Depends(get_floor_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
    project: Project = Depends(require_project_context_access),
) -> FloorsSetupResponse:
    try:
        floors.setup_floors(
            db,
            project_id=project_id,
            floor_count=body.floor_count,
            main_floor_index=body.main_floor_index,
        )
        db.commit()
        db.refresh(project)
    except FloorCountError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except FloorLockedError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return _floors_setup_response(db, project, artifacts)


@router.patch("/{project_id}/floors/source", response_model=FloorsSetupResponse)
def set_global_source(
    project_id: uuid.UUID,
    body: GlobalSourceRequest,
    db: Session = Depends(get_db_session),
    floors: FloorService = Depends(get_floor_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
    project: Project = Depends(require_project_context_access),
) -> FloorsSetupResponse:
    try:
        floors.set_global_source(db, project_id=project_id, source_type=body.source_type)
        db.commit()
        db.refresh(project)
    except (FloorCountError, FloorSourceError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return _floors_setup_response(db, project, artifacts)


@router.post("/{project_id}/floors/{floor_id}/floorplan-uploads", response_model=FloorplanUploadResponse)
async def upload_floorplan_for_floor(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db_session),
    uploads: UploadService = Depends(get_upload_service),
    floors: FloorService = Depends(get_floor_service),
    batch: FloorBatchService = Depends(get_floor_batch_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
    storage=Depends(get_storage),
    project: Project = Depends(require_project_context_access),
) -> FloorplanUploadResponse:
    floor = floors.get_floor(db, project_id, floor_id)
    if project.global_source_type != "upload":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Project source is not upload.")

    floors.prepare_floor_source_replacement(db, project, floor)

    raw = await file.read()
    try:
        row = uploads.create_upload(
            db,
            project_id=project_id,
            filename=file.filename or "floorplan",
            raw_bytes=raw,
            content_type=file.content_type,
            project_floor_id=floor.id,
            update_project_status=False,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.message) from exc

    if row.validation_status != "valid":
        db.commit()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=row.validation_error or "Invalid upload.")

    floors.mark_floor_upload_configured(db, floor)
    db.commit()

    if len(floors.list_floors(db, project_id)) == 1:
        batch.maybe_auto_process_single_floor(db, project_id=project_id, storage=storage, artifacts=artifacts)
        db.commit()

    preview_url = artifacts.url_for_key(row.preview_storage_uri) if row.preview_storage_uri else None
    source_url = artifacts.url_for_key(row.storage_uri) if row.storage_uri else None
    return FloorplanUploadResponse(
        floorplan_upload_id=row.id,
        project_id=project_id,
        validation_status=row.validation_status,
        original_filename=row.original_filename,
        file_size_bytes=row.file_size_bytes,
        mime_type=row.mime_type,
        source_url=source_url,
        preview_url=preview_url,
    )


@router.post("/{project_id}/floors/{floor_id}/template-floorplan", response_model=ProjectFloorResponse)
def select_template_for_floor(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    body: TemplateSelectRequest,
    db: Session = Depends(get_db_session),
    floors: FloorService = Depends(get_floor_service),
    batch: FloorBatchService = Depends(get_floor_batch_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
    storage=Depends(get_storage),
    project: Project = Depends(require_project_context_access),
) -> ProjectFloorResponse:
    try:
        floor = floors.set_floor_template_selection(
            db,
            project_id=project_id,
            floor_id=floor_id,
            template_id=body.template_id,
        )
        db.commit()
        if len(floors.list_floors(db, project_id)) == 1:
            batch.maybe_auto_process_single_floor(db, project_id=project_id, storage=storage, artifacts=artifacts)
            db.commit()
            db.refresh(floor)
    except FloorSourceError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return build_floor_response(db, floor, artifacts=artifacts)


@router.post("/{project_id}/floors/process-batch", response_model=ProjectResponse)
def process_floors_batch(
    project_id: uuid.UUID,
    db: Session = Depends(get_db_session),
    batch: FloorBatchService = Depends(get_floor_batch_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
    storage=Depends(get_storage),
    project: Project = Depends(require_project_context_access),
) -> ProjectResponse:
    try:
        response = batch.process_batch(db, project_id=project_id, storage=storage, artifacts=artifacts)
        db.commit()
        return response
    except FloorsNotReadyError as exc:
        if exc.processed_floor_ids:
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "blocking_floor_ids": [str(fid) for fid in exc.floor_ids],
                "processed_floor_ids": [str(fid) for fid in exc.processed_floor_ids],
            },
        ) from exc


@router.get("/{project_id}/floors/{floor_id}/review", response_model=ReviewResponse)
def load_floor_review(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    stage: str | None = Query(default=None),
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    reviews: ReviewService = Depends(get_review_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
) -> ReviewResponse:
    try:
        response = reviews.load_for_floor(
            db,
            project_id=project_id,
            floor_id=floor_id,
            artifacts=artifacts,
            stage=stage,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    db.commit()
    return response


@router.patch("/{project_id}/floors/{floor_id}/review", response_model=ReviewResponse)
def autosave_floor_review(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    body: ReviewUpdateRequest,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    reviews: ReviewService = Depends(get_review_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
) -> ReviewResponse:
    try:
        response = reviews.autosave_for_floor(
            db,
            project_id=project_id,
            floor_id=floor_id,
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
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ReviewConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    db.commit()
    return response


@router.post("/{project_id}/floors/{floor_id}/review/approve", response_model=ReviewResponse)
def approve_floor_review(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    reviews: ReviewService = Depends(get_review_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
) -> ReviewResponse:
    try:
        response = reviews.approve_for_floor(
            db,
            project_id=project_id,
            floor_id=floor_id,
            artifacts=artifacts,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ReviewApprovalBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=exc.validation.model_dump()) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    db.commit()
    return response


@router.post("/{project_id}/floors/{floor_id}/drawn-floorplan", response_model=ProjectFloorResponse)
def create_drawn_floorplan_for_floor(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    body: DrawnFloorplanCreateRequest,
    db: Session = Depends(get_db_session),
    drawn=Depends(get_drawn_floorplan_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
    project: Project = Depends(require_project_context_access),
) -> ProjectFloorResponse:
    try:
        floor = drawn.create_blank_for_floor(
            db,
            project_id=project_id,
            floor_id=floor_id,
            canvas_preset=body.canvas_preset,
            artifacts=artifacts,
        )
        db.commit()
        db.refresh(floor)
    except FloorSourceError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return build_floor_response(db, floor, artifacts=artifacts)


@router.put("/{project_id}/floors/{floor_id}/drawn-floorplan/grid", response_model=DrawnFloorplanGridResponse)
def save_drawn_floorplan_grid_for_floor(
    project_id: uuid.UUID,
    floor_id: uuid.UUID,
    body: DrawnFloorplanGridRequest,
    db: Session = Depends(get_db_session),
    drawn=Depends(get_drawn_floorplan_service),
    floors: FloorService = Depends(get_floor_service),
    batch: FloorBatchService = Depends(get_floor_batch_service),
    artifacts: ArtifactService = Depends(get_artifact_service),
    storage=Depends(get_storage),
    _project: Project = Depends(require_project_context_access),
) -> DrawnFloorplanGridResponse:
    try:
        response = drawn.save_grid_for_floor(
            db,
            project_id=project_id,
            floor_id=floor_id,
            struct=body.struct,
            artifacts=artifacts,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DrawnFloorplanNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DrawnFloorplanValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    db.commit()
    if len(floors.list_floors(db, project_id)) == 1:
        batch.maybe_auto_process_single_floor(db, project_id=project_id, storage=storage, artifacts=artifacts)
        db.commit()
    return response
