from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.config import get_settings
from app.services.generated_floorplan_service import GeneratedFloorplanService, GeneratedFloorplanUnavailableError

router = APIRouter(tags=["cubicasa-floorplans"])


@router.get("/cubicasa-floorplans/{sample_id:path}/preview")
def get_cubicasa_floorplan_preview(sample_id: str, floor: int = 1) -> FileResponse:
    settings = get_settings()
    if not settings.resolved_cubicasa_data_root.is_dir():
        raise HTTPException(status_code=503, detail="CubiCasa floor plan catalog is not available.")
    try:
        preview_path = GeneratedFloorplanService.resolve_preview_path(sample_id, floor=floor, settings=settings)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Preview not found.") from exc
    except GeneratedFloorplanUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return FileResponse(preview_path, media_type="image/png")
