from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache
from pathlib import Path

from fastapi import Depends
from sqlalchemy.orm import Session

from app.adapters.storage.local import LocalStorageAdapter
from app.config import get_settings
from app.db.session import get_db
from app.services.artifact_service import ArtifactService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.planner_run_service import PlannerRunService
from app.services.pricing_service import PricingService
from app.services.proposal_service import ProposalService
from app.services.project_service import ProjectService
from app.services.review_service import ReviewService
from app.services.risk_service import RiskService
from app.services.upload_service import UploadService


@lru_cache
def get_storage_root() -> Path:
    cfg = get_settings()
    root = Path(cfg.local_storage_root)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[1] / root
    return root


def get_storage() -> LocalStorageAdapter:
    return LocalStorageAdapter(get_storage_root())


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


def get_review_service(
    orchestrator: PlannerOrchestrator = Depends(get_planner_orchestrator),
    project_service: ProjectService = Depends(get_project_service),
    event_service: EventService = Depends(get_event_service),
) -> ReviewService:
    return ReviewService(orchestrator, project_service, event_service)


def get_risk_service(
    orchestrator: PlannerOrchestrator = Depends(get_planner_orchestrator),
    project_service: ProjectService = Depends(get_project_service),
    review_service: ReviewService = Depends(get_review_service),
    event_service: EventService = Depends(get_event_service),
) -> RiskService:
    return RiskService(orchestrator, project_service, review_service, event_service)


def get_proposal_service(
    orchestrator: PlannerOrchestrator = Depends(get_planner_orchestrator),
    project_service: ProjectService = Depends(get_project_service),
    review_service: ReviewService = Depends(get_review_service),
    event_service: EventService = Depends(get_event_service),
) -> ProposalService:
    return ProposalService(orchestrator, project_service, review_service, event_service)


def get_pricing_service(
    project_service: ProjectService = Depends(get_project_service),
    event_service: EventService = Depends(get_event_service),
) -> PricingService:
    return PricingService(project_service, event_service)


DbSession = Generator[Session, None, None]
get_db_session = get_db
