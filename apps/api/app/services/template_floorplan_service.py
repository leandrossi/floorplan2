from __future__ import annotations

import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.db.models.floorplan_template import FloorplanTemplate
from app.db.models.floorplan_upload import FloorplanUpload
from app.db.models.planner_run import PlannerRun
from app.db.models.project_floor import ProjectFloor
from app.services.artifact_service import ArtifactService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.project_service import ProjectService

TEMPLATE_PIPELINE_VERSION = "template"
_REPO_ROOT = Path(__file__).resolve().parents[4]
_CATALOG_ROOT = Path(__file__).resolve().parent.parent / "catalog" / "floorplan_templates"


def _ensure_src_path() -> None:
    src_path = str(_REPO_ROOT / "src")
    if src_path not in sys.path:
        sys.path.insert(0, src_path)


class TemplateFloorplanNotFoundError(Exception):
    pass


class TemplateFloorplanService:
    def __init__(
        self,
        orchestrator: PlannerOrchestrator | None = None,
        project_service: ProjectService | None = None,
    ) -> None:
        self._orchestrator = orchestrator or PlannerOrchestrator()
        self._projects = project_service or ProjectService()

    def get_active_template(self, db: Session, template_id: str) -> FloorplanTemplate:
        row = (
            db.query(FloorplanTemplate)
            .filter(FloorplanTemplate.template_id == template_id, FloorplanTemplate.is_active.is_(True))
            .order_by(FloorplanTemplate.version.desc())
            .first()
        )
        if row is None:
            raise TemplateFloorplanNotFoundError(template_id)
        return row

    def materialize_for_floor(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor: ProjectFloor,
        template: FloorplanTemplate,
        artifacts: ArtifactService,
    ) -> PlannerRun:
        _ensure_src_path()

        project = self._projects.get(db, project_id)
        upload = FloorplanUpload(
            project_id=project_id,
            project_floor_id=floor.id,
            original_filename=f"template-{template.template_id}",
            mime_type=None,
            file_size_bytes=0,
            validation_status="valid",
        )
        db.add(upload)
        db.flush()

        run = PlannerRun(
            project_id=project_id,
            project_floor_id=floor.id,
            floorplan_upload_id=upload.id,
            status="succeeded",
            phase="completed",
            progress=1.0,
            pipeline_version=TEMPLATE_PIPELINE_VERSION,
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )
        db.add(run)
        db.flush()

        workspace = self._orchestrator.workspace_for_project(project_id, run.id)
        run.workspace_prefix = workspace.root
        step04_dir = Path(workspace.processing_dir) / "step04"
        review_dir = Path(workspace.review_dir)
        step04_dir.mkdir(parents=True, exist_ok=True)

        struct = np.asarray(template.struct_json, dtype=np.uint8)
        rooms = np.asarray(template.rooms_json, dtype=np.int32)
        inferred = np.asarray(template.rooms_inferred_json, dtype=np.int32)

        np.save(step04_dir / "final_structure_matrix.npy", struct)
        np.save(step04_dir / "final_rooms_matrix.npy", rooms)
        np.save(step04_dir / "final_rooms_inferred_mask.npy", inferred)

        preview_path = step04_dir / "floor_like_preview.png"
        if template.preview_asset_path:
            source_preview = _CATALOG_ROOT / "previews" / Path(template.preview_asset_path).name
            if source_preview.is_file():
                shutil.copy2(source_preview, preview_path)

        from pipeline_common import PROJECT_ROOT
        from review_bundle_io import write_review_bundle

        bundle_path = write_review_bundle(
            step04_dir,
            PROJECT_ROOT / "config" / "pipeline_config.json",
            cell_size_m=float(template.cell_size_m),
        )

        review_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bundle_path, review_dir / "review_bundle.json")
        if preview_path.is_file():
            shutil.copy2(preview_path, review_dir / "floor_like_preview.png")

        bundle_artifact = artifacts.register(
            db,
            project_id=project_id,
            planner_run_id=run.id,
            kind="review_bundle",
            storage_uri=str(bundle_path),
            mime_type="application/json",
            metadata_json={"floor_id": str(floor.id), "floor_index": floor.floor_index, "template_id": template.template_id},
        )
        artifacts.register(
            db,
            project_id=project_id,
            planner_run_id=run.id,
            kind="review_preview",
            storage_uri=str(preview_path) if preview_path.is_file() else str(bundle_path),
            mime_type="image/png" if preview_path.is_file() else "application/json",
            metadata_json={"floor_id": str(floor.id), "floor_index": floor.floor_index},
        )
        bundle_artifact.project_floor_id = floor.id
        db.flush()
        return run
