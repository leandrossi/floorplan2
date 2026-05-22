from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache
from pathlib import Path

from fastapi import Depends
from sqlalchemy.orm import Session

from app.adapters.storage.local import LocalStorageAdapter
from app.config import Settings, get_settings
from app.db.session import get_db
from app.services.artifact_service import ArtifactService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.planner_run_service import PlannerRunService
from app.services.project_service import ProjectService
from app.services.upload_service import UploadService


@lru_cache
def get_storage_root(settings: Settings | None = None) -> Path:
    cfg = settings or get_settings()
    root = Path(cfg.local_storage_root)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[2] / root
    return root


def get_storage(settings: Settings = Depends(get_settings)) -> LocalStorageAdapter:
    return LocalStorageAdapter(get_storage_root(settings))


def get_project_service() -> ProjectService:
    return ProjectService()


def get_artifact_service(storage: LocalStorageAdapter = Depends(get_storage)) -> ArtifactService:
    return ArtifactService(storage)


def get_upload_service(
    storage: LocalStorageAdapter = Depends(get_storage),
    project_service: ProjectService = Depends(get_project_service),
    artifact_service: ArtifactService = Depends(get_artifact_service),
) -> UploadService:
    return UploadService(storage, project_service, artifact_service)


def get_planner_orchestrator() -> PlannerOrchestrator:
    return PlannerOrchestrator()


def get_planner_run_service(
    orchestrator: PlannerOrchestrator = Depends(get_planner_orchestrator),
    project_service: ProjectService = Depends(get_project_service),
) -> PlannerRunService:
    return PlannerRunService(orchestrator, project_service)


def get_event_service() -> EventService:
    return EventService()


DbSession = Generator[Session, None, None]
get_db_session = get_db
