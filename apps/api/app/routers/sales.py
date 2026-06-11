from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import AuthenticatedActor, get_admin_service, get_db_session, require_roles
from app.schemas.admin import (
    AdminAssistedProjectCreateRequest,
    AdminCheckoutLinkCreateRequest,
    AdminProjectDetailResponse,
    AdminProjectListResponse,
)
from app.schemas.sales import SalesCheckoutLinkResponse
from app.services.admin_service import AdminConflictError, AdminNotFoundError, AdminService
from app.services.checkout_service import CheckoutError, CheckoutNotFoundError

require_sales = require_roles("sales")

router = APIRouter(
    prefix="/sales",
    tags=["sales"],
    dependencies=[Depends(require_sales)],
)


@router.get("/projects", response_model=AdminProjectListResponse)
def list_projects(
    status: str | None = None,
    db: Session = Depends(get_db_session),
    admin: AdminService = Depends(get_admin_service),
) -> AdminProjectListResponse:
    return admin.list_projects(db, status=status, entry_context="assisted_sales")


@router.post("/projects", response_model=AdminProjectDetailResponse, status_code=201)
def create_assisted_project(
    body: AdminAssistedProjectCreateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_sales),
    admin: AdminService = Depends(get_admin_service),
) -> AdminProjectDetailResponse:
    response = admin.create_assisted_project(db, body, actor_identifier=actor.identifier)
    db.commit()
    return response


@router.get("/projects/{project_id}", response_model=AdminProjectDetailResponse)
def get_project(
    project_id: UUID,
    db: Session = Depends(get_db_session),
    admin: AdminService = Depends(get_admin_service),
) -> AdminProjectDetailResponse:
    try:
        response = admin.get_project(db, project_id)
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if response.entry_context != "assisted_sales":
        raise HTTPException(status_code=403, detail="Sales routes can only access assisted sales projects.")
    return response


@router.post("/projects/{project_id}/checkout-link", response_model=SalesCheckoutLinkResponse)
def create_checkout_link(
    project_id: UUID,
    body: AdminCheckoutLinkCreateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_sales),
    admin: AdminService = Depends(get_admin_service),
) -> SalesCheckoutLinkResponse:
    try:
        project = admin.get_project(db, project_id)
        if project.entry_context != "assisted_sales":
            raise HTTPException(status_code=403, detail="Sales routes can only access assisted sales projects.")
        response = admin.create_checkout_link(
            db,
            project_id,
            body,
            actor_identifier=actor.identifier,
        )
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (AdminConflictError, CheckoutError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except CheckoutNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    db.commit()
    return SalesCheckoutLinkResponse(checkout=response.checkout)
