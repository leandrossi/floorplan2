from __future__ import annotations

import json
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sqlalchemy.orm import Session

from app.api_responses import build_project_response
from app.db.models.artifact import Artifact
from app.db.models.floorplan_upload import FloorplanUpload
from app.db.models.planner_run import PlannerRun
from app.db.models.review import Review
from app.schemas.drawn import DrawnFloorplanGridResponse
from app.schemas.projects import ProjectResponse
from app.services.artifact_service import ArtifactService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.project_service import ProjectNotFoundError, ProjectService

_REPO_ROOT = Path(__file__).resolve().parents[4]


def _ensure_src_path() -> None:
    src_path = str(_REPO_ROOT / "src")
    if src_path not in sys.path:
        sys.path.insert(0, src_path)


class DrawnFloorplanNotFoundError(Exception):
    pass


class DrawnFloorplanValidationError(Exception):
    pass


class DrawnFloorplanService:
    def __init__(
        self,
        orchestrator: PlannerOrchestrator | None = None,
        project_service: ProjectService | None = None,
    ) -> None:
        self._orchestrator = orchestrator or PlannerOrchestrator()
        self._projects = project_service or ProjectService()

    def create_blank(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        canvas_preset: str,
        artifacts: ArtifactService,
    ) -> ProjectResponse:
        _ensure_src_path()
        from drawn_floorplan import CANVAS_PRESETS, DRAWN_PIPELINE_VERSION, make_blank_struct, write_drawn_step04

        project = self._projects.get(db, project_id)
        preset = CANVAS_PRESETS.get(canvas_preset, CANVAS_PRESETS["medium"])
        rows, cols = preset

        upload = FloorplanUpload(
            project_id=project_id,
            original_filename="drawn-floorplan",
            mime_type=None,
            file_size_bytes=0,
            validation_status="valid",
        )
        db.add(upload)
        db.flush()

        run = PlannerRun(
            project_id=project_id,
            floorplan_upload_id=upload.id,
            status="succeeded",
            phase="completed",
            progress=1.0,
            pipeline_version=DRAWN_PIPELINE_VERSION,
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )
        db.add(run)
        db.flush()

        workspace = self._orchestrator.workspace_for_project(project_id, run.id)
        run.workspace_prefix = workspace.root
        step04_dir = Path(workspace.processing_dir) / "step04"
        review_dir = Path(workspace.review_dir)

        struct = make_blank_struct(rows, cols)
        meta = write_drawn_step04(step04_dir, struct)
        bundle_path = Path(str(meta["bundle_path"]))
        preview_path = Path(str(meta["preview_path"]))

        review_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bundle_path, review_dir / "review_bundle.json")
        if preview_path.is_file():
            shutil.copy2(preview_path, review_dir / "floor_like_preview.png")

        self._register_artifacts(
            db,
            artifacts,
            project_id=project_id,
            planner_run_id=run.id,
            bundle_path=bundle_path,
            preview_path=preview_path,
        )
        self._projects.set_status(db, project, "review", current_step="review")
        db.flush()

        artifact_rows = artifacts.list_for_project(db, project_id)
        return build_project_response(
            db,
            project,
            artifacts=artifacts,
            active_upload=upload,
            latest_run=run,
            artifact_rows=artifact_rows,
        )

    def save_grid(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        struct: list[list[int]],
        artifacts: ArtifactService,
    ) -> DrawnFloorplanGridResponse:
        _ensure_src_path()
        from drawn_floorplan import DRAWN_PIPELINE_VERSION, write_drawn_step04

        self._projects.get(db, project_id)
        run = self._latest_drawn_run(db, project_id)
        if run is None:
            raise DrawnFloorplanNotFoundError("No drawn floorplan run found for project.")

        workspace = self._orchestrator.workspace_for_project(project_id, run.id)
        step04_dir = Path(workspace.processing_dir) / "step04"
        review_dir = Path(workspace.review_dir)

        existing_shape: tuple[int, int] | None = None
        bundle_artifact = (
            db.query(Artifact)
            .filter(
                Artifact.project_id == project_id,
                Artifact.planner_run_id == run.id,
                Artifact.kind == "review_bundle",
            )
            .order_by(Artifact.created_at.desc())
            .first()
        )
        if bundle_artifact is not None:
            bundle_doc: dict | None = None
            try:
                bundle_doc = json.loads(Path(bundle_artifact.storage_uri).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError, TypeError):
                bundle_doc = None
            if isinstance(bundle_doc, dict) and bundle_doc.get("grid_shape"):
                shape = bundle_doc["grid_shape"]
                if isinstance(shape, list) and len(shape) == 2:
                    existing_shape = (int(shape[0]), int(shape[1]))

        struct_arr = np.asarray(struct, dtype=np.uint8)
        if struct_arr.ndim != 2:
            raise DrawnFloorplanValidationError("struct must be a 2D matrix.")
        if existing_shape is not None and struct_arr.shape != existing_shape:
            raise DrawnFloorplanValidationError(
                f"struct shape {list(struct_arr.shape)} does not match canvas {list(existing_shape)}."
            )

        meta = write_drawn_step04(step04_dir, struct_arr)
        bundle_path = Path(str(meta["bundle_path"]))
        preview_path = Path(str(meta["preview_path"]))

        review_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bundle_path, review_dir / "review_bundle.json")
        if preview_path.is_file():
            shutil.copy2(preview_path, review_dir / "floor_like_preview.png")

        if bundle_artifact is None:
            bundle_artifact = self._register_artifacts(
                db,
                artifacts,
                project_id=project_id,
                planner_run_id=run.id,
                bundle_path=bundle_path,
                preview_path=preview_path,
            )
        else:
            bundle_artifact.storage_uri = str(bundle_path)
            preview_artifact = (
                db.query(Artifact)
                .filter(
                    Artifact.project_id == project_id,
                    Artifact.planner_run_id == run.id,
                    Artifact.kind == "review_preview",
                )
                .order_by(Artifact.created_at.desc())
                .first()
            )
            if preview_artifact is not None and preview_path.is_file():
                preview_artifact.storage_uri = str(preview_path)

        review = (
            db.query(Review)
            .filter(Review.project_id == project_id, Review.planner_run_id == run.id)
            .order_by(Review.created_at.desc())
            .first()
        )
        if review is not None:
            review.struct_patch_json = []

        db.flush()

        return DrawnFloorplanGridResponse(
            cell_size_m=float(meta["cell_size_m"]),
            grid_shape=[int(v) for v in meta["grid_shape"]],  # type: ignore[arg-type]
            estimated_width_m=float(meta["estimated_width_m"]),
            estimated_height_m=float(meta["estimated_height_m"]),
            review_bundle_artifact_id=bundle_artifact.id if bundle_artifact else None,
            review_bundle_url=artifacts.public_url(bundle_artifact) if bundle_artifact else None,
        )

    def _latest_drawn_run(self, db: Session, project_id: uuid.UUID) -> PlannerRun | None:
        from drawn_floorplan import DRAWN_PIPELINE_VERSION

        return (
            db.query(PlannerRun)
            .filter(
                PlannerRun.project_id == project_id,
                PlannerRun.status == "succeeded",
                PlannerRun.pipeline_version == DRAWN_PIPELINE_VERSION,
            )
            .order_by(PlannerRun.created_at.desc())
            .first()
        )

    def _register_artifacts(
        self,
        db: Session,
        artifacts: ArtifactService,
        *,
        project_id: uuid.UUID,
        planner_run_id: uuid.UUID,
        bundle_path: Path,
        preview_path: Path,
    ) -> Artifact:
        bundle_artifact = artifacts.register(
            db,
            project_id=project_id,
            planner_run_id=planner_run_id,
            kind="review_bundle",
            storage_uri=str(bundle_path),
            mime_type="application/json",
        )
        if preview_path.is_file():
            artifacts.register(
                db,
                project_id=project_id,
                planner_run_id=planner_run_id,
                kind="review_preview",
                storage_uri=str(preview_path),
                mime_type="image/png",
            )
        return bundle_artifact
