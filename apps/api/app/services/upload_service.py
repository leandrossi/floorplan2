from __future__ import annotations

import hashlib
import mimetypes
import re
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.adapters.storage.base import StorageAdapter
from app.config import get_settings
from app.db.models.floorplan_upload import FloorplanUpload
from app.services.artifact_service import ArtifactService
from app.services.project_service import ProjectService

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


class UploadValidationError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class UploadService:
    def __init__(
        self,
        storage: StorageAdapter,
        project_service: ProjectService | None = None,
        artifact_service: ArtifactService | None = None,
    ) -> None:
        self._storage = storage
        self._projects = project_service or ProjectService()
        self._artifacts = artifact_service or ArtifactService(storage)

    @staticmethod
    def _safe_filename(filename: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", filename).strip("._")
        return cleaned or "floorplan"

    def validate_extension(self, filename: str) -> None:
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise UploadValidationError(f"Unsupported file type: {ext or '(none)'}")

    def create_upload(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        filename: str,
        raw_bytes: bytes,
        content_type: str | None = None,
        project_floor_id: uuid.UUID | None = None,
        update_project_status: bool = True,
    ) -> FloorplanUpload:
        project = self._projects.get(db, project_id)
        safe_name = self._safe_filename(filename)
        row = FloorplanUpload(
            project_id=project_id,
            project_floor_id=project_floor_id,
            original_filename=safe_name,
            file_size_bytes=len(raw_bytes),
            validation_status="pending",
        )
        db.add(row)
        db.flush()

        if not raw_bytes:
            row.validation_status = "invalid"
            row.validation_error = "File is empty."
            db.flush()
            return row

        max_bytes = get_settings().max_upload_bytes
        if len(raw_bytes) > max_bytes:
            row.validation_status = "invalid"
            row.validation_error = f"File exceeds the maximum size of {get_settings().max_upload_mb} MB."
            db.flush()
            return row

        try:
            self.validate_extension(safe_name)
        except UploadValidationError as exc:
            row.validation_status = "invalid"
            row.validation_error = exc.message
            db.flush()
            return row

        checksum = hashlib.sha256(raw_bytes).hexdigest()
        mime_type = content_type or mimetypes.guess_type(safe_name)[0]
        storage_key = f"projects/{project_id}/uploads/{row.id}/{safe_name}"
        stored = self._storage.save_bytes(storage_key, raw_bytes, mime_type)

        row.checksum_sha256 = checksum
        row.mime_type = mime_type
        row.storage_uri = stored.key
        row.validation_status = "valid"
        row.validation_error = None

        if mime_type and mime_type.startswith("image/"):
            preview_key = f"projects/{project_id}/uploads/{row.id}/preview.png"
            preview = self._storage.save_bytes(preview_key, raw_bytes, mime_type)
            row.preview_storage_uri = preview.key

        self._artifacts.register(
            db,
            project_id=project_id,
            planner_run_id=None,
            kind="upload",
            storage_uri=stored.uri,
            mime_type=mime_type,
            checksum_sha256=checksum,
            project_floor_id=project_floor_id,
        )
        if row.preview_storage_uri:
            self._artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=None,
                kind="upload_preview",
                storage_uri=row.preview_storage_uri,
                mime_type=mime_type,
                project_floor_id=project_floor_id,
            )

        if update_project_status:
            self._projects.set_status(db, project, "uploaded", current_step="processing")
        db.flush()
        return row
