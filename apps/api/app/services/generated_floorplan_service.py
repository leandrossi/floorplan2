from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import unquote

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models.generated_floorplan_candidate import GeneratedFloorplanCandidate
from app.db.models.project_floor import ProjectFloor
from app.db.models.projects import Project
from app.schemas.generated_floorplans import (
    GeneratedFloorplanCandidateResponse,
    GeneratedFloorplanSearchRequest,
    GeneratedFloorplanSearchResponse,
)
from app.schemas.uploads import FloorplanUploadResponse
from app.services.artifact_service import ArtifactService
from app.catalog.floorplan_templates.cubicasa_dataset_poc import CubiCasaSearchSummary
from app.services.cubicasa_floorplan_search import (
    get_index,
    preview_url_for_sample,
    resolve_sample_preview_path,
    search_plans,
)
from app.services.floor_service import FloorService, FloorSourceError
from app.services.upload_service import UploadService


class GeneratedFloorplanUnavailableError(Exception):
    pass


class GeneratedFloorplanCandidateError(Exception):
    pass


class GeneratedFloorplanService:
    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def __init__(
        self,
        upload_service: UploadService | None = None,
        floor_service: FloorService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._uploads = upload_service
        self._floors = floor_service or FloorService()
        self._settings = settings or get_settings()

    def search_candidates(
        self,
        db: Session,
        *,
        project: Project,
        floor: ProjectFloor,
        body: GeneratedFloorplanSearchRequest,
    ) -> GeneratedFloorplanSearchResponse:
        if project.global_source_type != "generated":
            raise FloorSourceError("Project source is not generated.")

        project_floors = self._floors.list_floors(db, project.id)
        if len(body.floor_profiles) != len(project_floors):
            raise GeneratedFloorplanCandidateError(
                "floor_profiles length must match project floor count."
            )

        data_root = self._settings.resolved_cubicasa_data_root
        if not data_root.is_dir():
            raise GeneratedFloorplanUnavailableError("CubiCasa floor plan catalog is not available.")

        if floor.status in ("ready_for_review", "approved"):
            self._floors.prepare_floor_source_replacement(db, project, floor)

        for project_floor in project_floors:
            self._expire_pending_candidates(db, project_floor.id)

        limit = max(1, self._settings.cubicasa_search_limit)
        floor_profiles = [profile.model_dump() for profile in body.floor_profiles]
        summary, coverage_status = self._search_summary(data_root, floor_profiles, limit=limit)
        variants_returned = len(summary.candidates)

        search_id = uuid.uuid4()
        expires_at = datetime.now(timezone.utc) + timedelta(
            hours=self._settings.floorplan_gen_candidate_ttl_hours
        )
        params_json = {
            "floor_profiles": floor_profiles,
            "floor_count": len(floor_profiles),
        }

        anchor_floor = project_floors[0]
        responses: list[GeneratedFloorplanCandidateResponse] = []
        for rank, result in enumerate(summary.candidates, start=1):
            sample_id = result.plan.sample_id
            sample_floor_count = result.plan.floor_count
            counts_by_floor = list(result.plan.counts_by_floor or (result.plan.counts,))
            preview_urls = [
                preview_url_for_sample(sample_id, floor_index)
                for floor_index in range(1, sample_floor_count + 1)
            ]
            row = GeneratedFloorplanCandidate(
                project_id=project.id,
                project_floor_id=anchor_floor.id,
                generation_id=search_id,
                storage_uri=sample_id,
                prompt_text=result.match_explanation,
                generation_params_json=params_json,
                candidate_index=rank - 1,
                expires_at=expires_at,
            )
            db.add(row)
            db.flush()
            responses.append(
                GeneratedFloorplanCandidateResponse(
                    candidate_id=row.id,
                    rank=rank,
                    sample_id=sample_id,
                    preview_url=preview_urls[0],
                    preview_urls=preview_urls,
                    sample_floor_count=sample_floor_count,
                    environment_counts=counts_by_floor[0],
                    environment_counts_by_floor=counts_by_floor,
                    match_quality=result.match_quality,
                    match_explanation=result.match_explanation,
                )
            )

        return GeneratedFloorplanSearchResponse(
            search_id=search_id,
            limit=limit,
            total_candidates_found=summary.total_candidates_found,
            variants_returned=variants_returned,
            coverage_status=coverage_status,
            candidates=responses,
        )

    def select_candidate(
        self,
        db: Session,
        *,
        project: Project,
        floor: ProjectFloor,
        candidate_id: uuid.UUID,
        artifacts: ArtifactService,
    ) -> FloorplanUploadResponse:
        if project.global_source_type != "generated":
            raise FloorSourceError("Project source is not generated.")
        if self._uploads is None:
            raise GeneratedFloorplanUnavailableError("Upload service is not configured.")

        candidate = (
            db.query(GeneratedFloorplanCandidate)
            .filter(
                GeneratedFloorplanCandidate.id == candidate_id,
                GeneratedFloorplanCandidate.project_id == project.id,
            )
            .first()
        )
        if candidate is None:
            raise GeneratedFloorplanCandidateError("Candidate not found for this project.")
        if candidate.selected_at is not None:
            raise GeneratedFloorplanCandidateError("Candidate was already used.")
        if self._as_utc(candidate.expires_at) < datetime.now(timezone.utc):
            raise GeneratedFloorplanCandidateError("Candidate expired. Search again for new options.")

        project_floors = sorted(self._floors.list_floors(db, project.id), key=lambda row: row.floor_index)
        if not project_floors:
            raise GeneratedFloorplanCandidateError("Project has no floors configured.")

        for project_floor in project_floors:
            if project_floor.status in ("ready_for_review", "approved"):
                self._floors.prepare_floor_source_replacement(db, project, project_floor)

        data_root = self._settings.resolved_cubicasa_data_root
        if not data_root.is_dir():
            raise GeneratedFloorplanUnavailableError("CubiCasa floor plan catalog is not available.")

        sample_id = candidate.storage_uri
        index = get_index(data_root)
        plan = next((entry for entry in index if entry.sample_id == sample_id), None)
        if plan is None:
            raise GeneratedFloorplanCandidateError("Catalog sample is no longer available.")
        if plan.floor_count != len(project_floors):
            raise GeneratedFloorplanCandidateError("Catalog sample floor count does not match the project.")

        uploads: list[FloorplanUploadResponse] = []
        for project_floor in project_floors:
            floor_number = project_floor.floor_index + 1
            preview_path = resolve_sample_preview_path(data_root, sample_id, floor=floor_number)
            raw_bytes = preview_path.read_bytes()
            filename = f"catalog-floorplan-{floor_number}.png"
            row = self._uploads.create_upload(
                db,
                project_id=project.id,
                filename=filename,
                raw_bytes=raw_bytes,
                content_type="image/png",
                project_floor_id=project_floor.id,
                update_project_status=False,
            )
            if row.validation_status != "valid":
                raise GeneratedFloorplanCandidateError(row.validation_error or "Invalid catalog image.")
            self._floors.mark_floor_upload_configured(db, project_floor)
            preview_url = artifacts.url_for_key(row.preview_storage_uri) if row.preview_storage_uri else None
            source_url = artifacts.url_for_key(row.storage_uri) if row.storage_uri else None
            uploads.append(
                FloorplanUploadResponse(
                    floorplan_upload_id=row.id,
                    validation_status=row.validation_status,
                    original_filename=row.original_filename,
                    file_size_bytes=row.file_size_bytes,
                    mime_type=row.mime_type,
                    source_url=source_url,
                    preview_url=preview_url,
                )
            )
        candidate.selected_at = datetime.now(timezone.utc)
        db.flush()

        active_upload = next(
            (upload for upload, project_floor in zip(uploads, project_floors) if project_floor.id == floor.id),
            uploads[0],
        )
        return active_upload

    @staticmethod
    def resolve_preview_path(sample_id: str, *, floor: int = 1, settings: Settings | None = None) -> Path:
        cfg = settings or get_settings()
        data_root = cfg.resolved_cubicasa_data_root
        decoded = unquote(sample_id)
        return resolve_sample_preview_path(data_root, decoded, floor=floor)

    def _expire_pending_candidates(self, db: Session, floor_id: uuid.UUID) -> None:
        now = datetime.now(timezone.utc)
        pending = (
            db.query(GeneratedFloorplanCandidate)
            .filter(
                GeneratedFloorplanCandidate.project_floor_id == floor_id,
                GeneratedFloorplanCandidate.selected_at.is_(None),
            )
            .all()
        )
        for row in pending:
            if self._as_utc(row.expires_at) > now:
                row.expires_at = now

    @staticmethod
    def _search_summary(
        data_root: Path,
        floor_profiles: list[dict],
        *,
        limit: int,
    ) -> tuple[CubiCasaSearchSummary, Literal["full", "partial", "similar", "none"]]:
        exact_summary = search_plans(data_root, floor_profiles, limit=limit, exact_only=True)
        if exact_summary.total_candidates_found > 0:
            variants_returned = len(exact_summary.candidates)
            return exact_summary, GeneratedFloorplanService._coverage_status(variants_returned, limit)

        similar_summary = search_plans(data_root, floor_profiles, limit=limit, exact_only=False)
        variants_returned = len(similar_summary.candidates)
        if variants_returned == 0:
            return similar_summary, "none"
        return similar_summary, "similar"

    @staticmethod
    def _coverage_status(variants_returned: int, limit: int) -> Literal["full", "partial", "none"]:
        if variants_returned == 0:
            return "none"
        if variants_returned >= limit:
            return "full"
        return "partial"
