from uuid import UUID

from pydantic import BaseModel


class FloorplanUploadResponse(BaseModel):
    floorplan_upload_id: UUID
    validation_status: str
    original_filename: str
    file_size_bytes: int
    preview_url: str | None = None
    validation_error: str | None = None
