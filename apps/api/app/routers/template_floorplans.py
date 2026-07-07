from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.deps import get_db_session, get_floor_batch_service, get_floor_service, get_storage, get_template_import_service, require_project_context_access
from app.db.models.projects import Project
from app.schemas.floors import TemplateCandidateResponse, TemplateSearchResponse
from app.services.floor_batch_service import FloorBatchService
from app.services.floor_service import FloorService
from app.services.floorplan_template_import_service import FloorplanTemplateImportService

router = APIRouter(prefix="/projects", tags=["template-floorplans"])

_CATALOG_DIR = Path(__file__).resolve().parent.parent / "catalog" / "floorplan_templates"


def _ensure_catalog_seeded(db: Session, importer: FloorplanTemplateImportService) -> None:
    if not (_CATALOG_DIR / "catalog.json").is_file():
        from app.catalog.floorplan_templates.build_seed_templates import write_seed_files

        write_seed_files(_CATALOG_DIR)
    if importer.catalog_is_current(db, _CATALOG_DIR):
        return
    importer.import_from_catalog_dir(db, _CATALOG_DIR)
    db.commit()


@router.get("/{project_id}/template-floorplans", response_model=TemplateSearchResponse)
def search_template_floorplans(
    project_id: uuid.UUID,
    dormitorios: int = Query(0, ge=0),
    banos: int = Query(0, ge=0),
    cocina: int = Query(0, ge=0),
    living_comedor: int = Query(0, ge=0),
    lavadero: int = Query(0, ge=0),
    cochera: int = Query(0, ge=0),
    oficina_escritorio: int = Query(0, ge=0),
    otros: int = Query(0, ge=0),
    db: Session = Depends(get_db_session),
    importer: FloorplanTemplateImportService = Depends(get_template_import_service),
    project: Project = Depends(require_project_context_access),
) -> TemplateSearchResponse:
    counts = {
        "dormitorios": dormitorios,
        "banos": banos,
        "cocina": cocina,
        "living_comedor": living_comedor,
        "lavadero": lavadero,
        "cochera": cochera,
        "oficina_escritorio": oficina_escritorio,
        "otros": otros,
    }
    _ensure_catalog_seeded(db, importer)
    ranked = importer.search(db, counts=counts, limit=5)
    candidates = [
        TemplateCandidateResponse(
            template_id=template.template_id,
            label=template.label,
            environment_counts=template.environment_counts_json,
            match_quality=quality,
            match_explanation=explanation,
            rank=template.variant_index or (index + 1),
            preview_url=f"/api/catalog/floorplan-templates/{template.template_id}/preview" if template.preview_asset_path else None,
            variant_index=template.variant_index,
            rooms_metadata=template.rooms_metadata_json,
        )
        for index, (template, _distance, _exact, quality, explanation) in enumerate(ranked)
    ]
    returned = len(candidates)
    expected = 5
    if returned == 0:
        coverage_status = "none"
    elif returned < expected:
        coverage_status = "partial"
    else:
        coverage_status = "full"
    return TemplateSearchResponse(
        candidates=candidates,
        variants_expected=expected,
        variants_returned=returned,
        coverage_status=coverage_status,
    )


@router.post("/{project_id}/template-floorplans/seed", status_code=status.HTTP_204_NO_CONTENT)
def seed_template_catalog(
    db: Session = Depends(get_db_session),
    importer: FloorplanTemplateImportService = Depends(get_template_import_service),
) -> None:
    """Dev/test helper: import repo catalog into the database."""
    _ensure_catalog_seeded(db, importer)
