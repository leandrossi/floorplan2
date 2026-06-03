from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.adapters.email import EmailAdapter, LoggingEmailAdapter, SmtpEmailAdapter
from app.adapters.payment import ManualPaymentAdapter, PaymentAdapter, StripePaymentAdapter
from app.adapters.storage.local import LocalStorageAdapter
from app.adapters.storage.s3 import S3StorageAdapter
from app.config import get_settings
from app.db.session import get_db
from app.services.artifact_service import ArtifactService
from app.services.admin_service import AdminService
from app.services.checkout_service import CheckoutService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.planner_run_service import PlannerRunService
from app.services.pricing_service import PricingService
from app.services.proposal_service import ProposalService
from app.services.project_service import ProjectService
from app.services.review_service import ReviewService
from app.services.risk_service import RiskService
from app.services.upload_service import UploadService


@dataclass(frozen=True)
class AdminActor:
    identifier: str


@lru_cache
def get_storage_root() -> Path:
    cfg = get_settings()
    root = Path(cfg.local_storage_root)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[1] / root
    return root


def get_storage():
    cfg = get_settings()
    if cfg.storage_provider == "s3":
        return S3StorageAdapter(
            bucket=cfg.s3_bucket or "",
            region=cfg.s3_region,
            endpoint_url=cfg.s3_endpoint_url,
            access_key_id=cfg.s3_access_key_id or "",
            secret_access_key=cfg.s3_secret_access_key or "",
            force_path_style=cfg.s3_force_path_style,
        )
    return LocalStorageAdapter(get_storage_root())


def get_payment_adapter() -> PaymentAdapter:
    cfg = get_settings()
    if cfg.payment_provider == "stripe":
        return StripePaymentAdapter(
            secret_key=cfg.stripe_secret_key or "",
            webhook_secret=cfg.stripe_webhook_secret or "",
            success_url=cfg.payment_success_url,
            cancel_url=cfg.payment_cancel_url,
        )
    return ManualPaymentAdapter(webhook_secret=cfg.payment_webhook_secret)


def get_email_adapter() -> EmailAdapter:
    cfg = get_settings()
    if cfg.email_provider == "smtp":
        return SmtpEmailAdapter(
            host=cfg.smtp_host or "",
            port=cfg.smtp_port,
            username=cfg.smtp_username or "",
            password=cfg.smtp_password or "",
            from_address=cfg.email_from_address,
            reply_to=cfg.email_reply_to,
            use_tls=cfg.smtp_use_tls,
        )
    return LoggingEmailAdapter(fail_sends=cfg.logging_email_fail_sends)


def get_project_service() -> ProjectService:
    return ProjectService()


def get_artifact_service(storage=Depends(get_storage)) -> ArtifactService:
    return ArtifactService(storage, access_secret=get_settings().artifact_access_secret)


def get_upload_service(
    storage=Depends(get_storage),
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


def get_checkout_service(
    payment_adapter: PaymentAdapter = Depends(get_payment_adapter),
    email_adapter: EmailAdapter = Depends(get_email_adapter),
    event_service: EventService = Depends(get_event_service),
) -> CheckoutService:
    return CheckoutService(payment_adapter, email_adapter, event_service)


def get_admin_service(
    checkout_service: CheckoutService = Depends(get_checkout_service),
    event_service: EventService = Depends(get_event_service),
    artifact_service: ArtifactService = Depends(get_artifact_service),
) -> AdminService:
    return AdminService(checkout_service, event_service, artifact_service)


def require_admin(x_admin_token: str | None = Header(default=None, alias="X-Admin-Token")) -> AdminActor:
    cfg = get_settings()
    if not x_admin_token or x_admin_token != cfg.admin_api_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
        )
    return AdminActor(identifier="admin")


DbSession = Generator[Session, None, None]
get_db_session = get_db
