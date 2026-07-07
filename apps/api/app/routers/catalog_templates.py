from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.models.floorplan_template import FloorplanTemplate
from app.deps import get_db_session

router = APIRouter(prefix="/catalog", tags=["catalog"])

_CATALOG_DIR = Path(__file__).resolve().parent.parent / "catalog" / "floorplan_templates"


@router.get("/floorplan-templates/{template_id}/preview")
def get_floorplan_template_preview(
    template_id: str,
    db: Session = Depends(get_db_session),
) -> FileResponse:
    template = (
        db.query(FloorplanTemplate)
        .filter(FloorplanTemplate.template_id == template_id, FloorplanTemplate.is_active.is_(True))
        .order_by(FloorplanTemplate.version.desc())
        .first()
    )
    if template is None or not template.preview_asset_path:
        raise HTTPException(status_code=404, detail="Template preview not found.")

    preview_path = _CATALOG_DIR / "previews" / Path(template.preview_asset_path).name
    if not preview_path.is_file():
        raise HTTPException(status_code=404, detail="Template preview file not found.")

    return FileResponse(preview_path, media_type="image/png")
