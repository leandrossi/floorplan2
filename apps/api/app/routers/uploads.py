from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.models.projects import Project
from app.deps import get_artifact_service, get_db_session, get_upload_service, require_project_context_access
from app.schemas.uploads import FloorplanUploadResponse
from app.services.project_service import ProjectNotFoundError
from app.services.upload_service import UploadService

router = APIRouter(prefix="/projects", tags=["uploads"])


@router.post("/{project_id}/floorplan-uploads", response_model=FloorplanUploadResponse)
async def upload_floorplan(
    project_id: UUID,
    file: UploadFile = File(...),
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    uploads: UploadService = Depends(get_upload_service),
    artifacts=Depends(get_artifact_service),
) -> FloorplanUploadResponse:
    raw = await file.read()
    filename = file.filename or "floorplan.png"
    try:
        row = uploads.create_upload(
            db,
            project_id=project_id,
            filename=filename,
            raw_bytes=raw,
            content_type=file.content_type,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    db.commit()
    preview_url = (
        artifacts.url_for_key(row.preview_storage_uri) if row.preview_storage_uri else None
    )
    source_url = artifacts.url_for_key(row.storage_uri) if row.storage_uri else None
    return FloorplanUploadResponse(
        floorplan_upload_id=row.id,
        validation_status=row.validation_status,
        original_filename=row.original_filename,
        file_size_bytes=row.file_size_bytes,
        mime_type=row.mime_type,
        source_url=source_url,
        preview_url=preview_url,
        validation_error=row.validation_error,
    )
