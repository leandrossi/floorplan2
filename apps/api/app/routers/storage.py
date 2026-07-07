from __future__ import annotations

import mimetypes

from fastapi import APIRouter, Depends, HTTPException, Response

from app.deps import get_storage

router = APIRouter(prefix="/storage", tags=["storage"])


@router.get("/{storage_key:path}")
def get_storage_object(
    storage_key: str,
    storage=Depends(get_storage),
) -> Response:
    try:
        data = storage.read_bytes(storage_key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Storage object not found.") from exc

    content_type = mimetypes.guess_type(storage_key)[0] or "application/octet-stream"
    return Response(content=data, media_type=content_type)
