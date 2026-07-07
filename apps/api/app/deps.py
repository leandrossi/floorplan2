from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable, Literal
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.adapters.email import EmailAdapter, LoggingEmailAdapter, SmtpEmailAdapter
from app.adapters.llm import LlmAdapter, OpenAiLlmAdapter
from app.adapters.payment import ManualPaymentAdapter, PaymentAdapter, StripePaymentAdapter
from app.adapters.storage.local import LocalStorageAdapter
from app.adapters.storage.s3 import S3StorageAdapter
from app.config import get_settings
from app.db.models.projects import Project
from app.db.session import get_db
from app.services.artifact_service import ArtifactService
from app.services.admin_matrix_correction_service import AdminMatrixCorrectionService
from app.services.admin_service import AdminService
from app.services.checkout_service import CheckoutService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.planner_run_service import PlannerRunService
from app.services.pricing_service import PricingService
from app.services.proposal_service import ProposalService
from app.services.project_service import ProjectNotFoundError, ProjectService
from app.services.review_service import ReviewService
from app.services.risk_service import RiskService
from app.services.assistant_admin_service import AssistantAdminService
from app.services.assistant_service import AssistantService
from app.services.drawn_floorplan_service import DrawnFloorplanService
from app.services.upload_service import UploadService


ActorRole = Literal["customer", "sales", "supervisor", "admin"]
EntryContext = Literal["self_serve", "assisted_sales"]
VALID_ACTOR_ROLES: set[str] = {"customer", "sales", "supervisor", "admin"}
VALID_ENTRY_CONTEXTS: set[str] = {"self_serve", "assisted_sales"}
ASSISTED_PROJECT_ROLES: set[str] = {"sales"}


@dataclass(frozen=True)
class AuthenticatedActor:
    user_id: UUID | None
    email: str | None
    role: ActorRole
    identifier: str


AdminActor = AuthenticatedActor
DbSession = Generator[Session, None, None]
get_db_session = get_db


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


def get_floor_service() -> FloorService:
    from app.services.floor_service import FloorService

    return FloorService()


def get_drawn_floorplan_service(
    orchestrator: PlannerOrchestrator = Depends(get_planner_orchestrator),
    project_service: ProjectService = Depends(get_project_service),
    floor_service: FloorService = Depends(get_floor_service),
) -> DrawnFloorplanService:
    return DrawnFloorplanService(orchestrator, project_service, floor_service)


def get_floor_batch_service(
    floor_service: FloorService = Depends(get_floor_service),
    planner_runs: PlannerRunService = Depends(get_planner_run_service),
) -> FloorBatchService:
    from app.services.floor_batch_service import FloorBatchService
    from app.services.template_floorplan_service import TemplateFloorplanService

    return FloorBatchService(floor_service, planner_runs, TemplateFloorplanService())


def get_template_import_service() -> FloorplanTemplateImportService:
    from app.services.floorplan_template_import_service import FloorplanTemplateImportService

    return FloorplanTemplateImportService()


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


def get_llm_adapter() -> LlmAdapter | None:
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    return OpenAiLlmAdapter(settings.openai_api_key)


def get_generated_floorplan_service(
    upload_service: UploadService = Depends(get_upload_service),
    floor_service: FloorService = Depends(get_floor_service),
) -> GeneratedFloorplanService:
    from app.services.generated_floorplan_service import GeneratedFloorplanService

    return GeneratedFloorplanService(upload_service, floor_service)


def get_assistant_service(
    llm: LlmAdapter | None = Depends(get_llm_adapter),
    proposal_service: ProposalService = Depends(get_proposal_service),
    event_service: EventService = Depends(get_event_service),
) -> AssistantService:
    return AssistantService(llm=llm, proposal_service=proposal_service, event_service=event_service)


def get_assistant_admin_service(
    assistant: AssistantService = Depends(get_assistant_service),
) -> AssistantAdminService:
    return AssistantAdminService(invalidate_cache=assistant.invalidate_config_cache)


def get_admin_matrix_correction_service(
    admin_service: AdminService = Depends(get_admin_service),
    review_service: ReviewService = Depends(get_review_service),
    risk_service: RiskService = Depends(get_risk_service),
    proposal_service: ProposalService = Depends(get_proposal_service),
    pricing_service: PricingService = Depends(get_pricing_service),
    drawn_service: DrawnFloorplanService = Depends(get_drawn_floorplan_service),
    event_service: EventService = Depends(get_event_service),
) -> AdminMatrixCorrectionService:
    return AdminMatrixCorrectionService(
        admin_service,
        review_service,
        risk_service,
        proposal_service,
        pricing_service,
        drawn_service,
        event_service,
    )


def get_optional_authenticated_actor(
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    x_actor_role: str | None = Header(default=None, alias="X-Actor-Role"),
    x_actor_id: str | None = Header(default=None, alias="X-Actor-Id"),
    x_actor_email: str | None = Header(default=None, alias="X-Actor-Email"),
) -> AuthenticatedActor | None:
    cfg = get_settings()
    if x_admin_token is not None:
        if x_admin_token != cfg.admin_api_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Admin authentication required.",
            )
        return AuthenticatedActor(
            user_id=None,
            email=None,
            role="admin",
            identifier="admin",
        )

    if x_actor_role is None:
        return None

    role = x_actor_role.strip().lower()
    if role not in VALID_ACTOR_ROLES:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unsupported actor role.",
        )

    user_id: UUID | None = None
    if x_actor_id:
        try:
            user_id = UUID(x_actor_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid actor id.",
            ) from exc

    email = x_actor_email.strip() if x_actor_email and x_actor_email.strip() else None
    identifier = email or (str(user_id) if user_id else role)
    return AuthenticatedActor(
        user_id=user_id,
        email=email,
        role=role,  # type: ignore[arg-type]
        identifier=identifier,
    )


def get_authenticated_actor(
    actor: AuthenticatedActor | None = Depends(get_optional_authenticated_actor),
) -> AuthenticatedActor:
    if actor is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return actor


def require_roles(*roles: str) -> Callable[..., AuthenticatedActor]:
    allowed = {role.strip().lower() for role in roles}

    def dependency(actor: AuthenticatedActor = Depends(get_authenticated_actor)) -> AuthenticatedActor:
        if actor.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(sorted(allowed))}.",
            )
        return actor

    return dependency


def require_admin(
    actor: AuthenticatedActor = Depends(require_roles("admin", "supervisor")),
) -> AuthenticatedActor:
    return actor


def normalize_entry_context_header(x_entry_context: str | None) -> EntryContext | None:
    if x_entry_context is None:
        return None

    entry_context = x_entry_context.strip().lower()
    if entry_context not in VALID_ENTRY_CONTEXTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unsupported entry context.",
        )
    return entry_context  # type: ignore[return-value]


def ensure_project_context_access(
    project: Project,
    actor: AuthenticatedActor | None,
    x_entry_context: str | None = None,
) -> Project:
    requested_entry_context = normalize_entry_context_header(x_entry_context)
    if requested_entry_context is not None and project.entry_context != requested_entry_context:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Project entry context does not match this wizard route.",
        )

    if project.entry_context == "self_serve":
        return project
    if project.entry_context == "assisted_sales":
        if actor is not None and actor.role in ASSISTED_PROJECT_ROLES:
            return project
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Assisted sales project requires sales access.",
        )
    if actor is not None and actor.role in {"admin", "supervisor"}:
        return project
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Project context is not available from this route.",
    )


def require_project_context_access(
    project_id: UUID,
    db: Session = Depends(get_db_session),
    projects: ProjectService = Depends(get_project_service),
    actor: AuthenticatedActor | None = Depends(get_optional_authenticated_actor),
    x_entry_context: str | None = Header(default=None, alias="X-Entry-Context"),
) -> Project:
    try:
        project = projects.get(db, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ensure_project_context_access(project, actor, x_entry_context)
