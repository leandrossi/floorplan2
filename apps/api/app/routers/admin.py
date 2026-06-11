from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import (
    AuthenticatedActor,
    get_admin_matrix_correction_service,
    get_admin_service,
    get_artifact_service,
    get_db_session,
    require_roles,
)
from app.schemas.admin import (
    AdminAssistedProjectCreateRequest,
    AdminCatalogPriceCreateRequest,
    AdminCatalogProductCreateRequest,
    AdminCatalogProductResponse,
    AdminCatalogProductUpdateRequest,
    AdminCatalogResponse,
    AdminCheckoutLinkCreateRequest,
    AdminCheckoutLinkResponse,
    AdminFulfillmentOrderListResponse,
    AdminFulfillmentUpdateRequest,
    AdminFulfillmentUpdateResponse,
    AdminOrderDetailResponse,
    AdminOrderListResponse,
    AdminOrderMatrixCorrectRequest,
    AdminOrderMatrixCorrectResponse,
    AdminOrderMatrixResponse,
    AdminProjectDetailResponse,
    AdminProjectListResponse,
)
from app.schemas.orders import EmailResponse
from app.services.admin_matrix_correction_service import (
    AdminMatrixCorrectionBlockedError,
    AdminMatrixCorrectionError,
    AdminMatrixCorrectionService,
)
from app.services.admin_service import AdminConflictError, AdminNotFoundError, AdminService
from app.services.checkout_service import CheckoutError, CheckoutNotFoundError
from app.services.review_service import ReviewNotReadyError

require_admin_or_supervisor = require_roles("admin", "supervisor")

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin_or_supervisor)],
)


@router.get("/orders", response_model=AdminOrderListResponse)
def list_orders(
    db: Session = Depends(get_db_session),
    admin: AdminService = Depends(get_admin_service),
) -> AdminOrderListResponse:
    return admin.list_orders(db)


@router.get("/fulfillment/orders", response_model=AdminFulfillmentOrderListResponse)
def list_fulfillment_orders(
    fulfillment_status: str | None = None,
    db: Session = Depends(get_db_session),
    admin: AdminService = Depends(get_admin_service),
) -> AdminFulfillmentOrderListResponse:
    return admin.list_fulfillment_orders(db, fulfillment_status=fulfillment_status)


@router.get("/orders/{order_id}", response_model=AdminOrderDetailResponse)
def get_order(
    order_id: UUID,
    db: Session = Depends(get_db_session),
    admin: AdminService = Depends(get_admin_service),
) -> AdminOrderDetailResponse:
    try:
        return admin.get_order(db, order_id)
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/orders/{order_id}/matrix", response_model=AdminOrderMatrixResponse)
def get_order_matrix(
    order_id: UUID,
    db: Session = Depends(get_db_session),
    matrix: AdminMatrixCorrectionService = Depends(get_admin_matrix_correction_service),
    artifacts=Depends(get_artifact_service),
) -> AdminOrderMatrixResponse:
    try:
        return matrix.get_matrix(db, order_id, artifacts=artifacts)
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/orders/{order_id}/matrix", response_model=AdminOrderMatrixCorrectResponse)
def correct_order_matrix(
    order_id: UUID,
    body: AdminOrderMatrixCorrectRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    matrix: AdminMatrixCorrectionService = Depends(get_admin_matrix_correction_service),
    artifacts=Depends(get_artifact_service),
) -> AdminOrderMatrixCorrectResponse:
    try:
        response = matrix.correct_matrix(
            db,
            order_id,
            body,
            artifacts=artifacts,
            actor_identifier=actor.identifier,
        )
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AdminMatrixCorrectionBlockedError as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": exc.reason, "validation": exc.validation},
        ) from exc
    except (AdminMatrixCorrectionError, ReviewNotReadyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.patch("/orders/{order_id}/fulfillment", response_model=AdminFulfillmentUpdateResponse)
def update_fulfillment(
    order_id: UUID,
    body: AdminFulfillmentUpdateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    admin: AdminService = Depends(get_admin_service),
) -> AdminFulfillmentUpdateResponse:
    try:
        response = admin.update_fulfillment_status(
            db,
            order_id,
            fulfillment_status=body.fulfillment_status,
            actor_identifier=actor.identifier,
        )
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AdminConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.post("/orders/{order_id}/emails/order-confirmation", response_model=EmailResponse)
def resend_order_confirmation(
    order_id: UUID,
    db: Session = Depends(get_db_session),
    admin: AdminService = Depends(get_admin_service),
) -> EmailResponse:
    try:
        response = admin.resend_order_confirmation(db, order_id)
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AdminConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.get("/catalog", response_model=AdminCatalogResponse)
def list_catalog(
    currency: str | None = None,
    db: Session = Depends(get_db_session),
    admin: AdminService = Depends(get_admin_service),
) -> AdminCatalogResponse:
    return admin.list_catalog(db, currency=currency)


@router.post("/catalog/products", response_model=AdminCatalogProductResponse, status_code=201)
def create_catalog_product(
    body: AdminCatalogProductCreateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    admin: AdminService = Depends(get_admin_service),
) -> AdminCatalogProductResponse:
    try:
        response = admin.create_catalog_product(db, body, actor_identifier=actor.identifier)
    except AdminConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.patch("/catalog/products/{product_id}", response_model=AdminCatalogProductResponse)
def update_catalog_product(
    product_id: UUID,
    body: AdminCatalogProductUpdateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    admin: AdminService = Depends(get_admin_service),
) -> AdminCatalogProductResponse:
    try:
        response = admin.update_catalog_product(
            db,
            product_id,
            body,
            actor_identifier=actor.identifier,
        )
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AdminConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.post("/catalog/products/{product_id}/prices", response_model=AdminCatalogProductResponse)
def create_catalog_price(
    product_id: UUID,
    body: AdminCatalogPriceCreateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    admin: AdminService = Depends(get_admin_service),
) -> AdminCatalogProductResponse:
    try:
        response = admin.create_catalog_price(
            db,
            product_id,
            body,
            actor_identifier=actor.identifier,
        )
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    db.commit()
    return response


@router.get("/projects", response_model=AdminProjectListResponse)
def list_projects(
    status: str | None = None,
    entry_context: str | None = None,
    db: Session = Depends(get_db_session),
    admin: AdminService = Depends(get_admin_service),
) -> AdminProjectListResponse:
    return admin.list_projects(db, status=status, entry_context=entry_context)


@router.post("/projects", response_model=AdminProjectDetailResponse, status_code=201)
def create_assisted_project(
    body: AdminAssistedProjectCreateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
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
        return admin.get_project(db, project_id)
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/projects/{project_id}/checkout-link", response_model=AdminCheckoutLinkResponse)
def create_checkout_link(
    project_id: UUID,
    body: AdminCheckoutLinkCreateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    admin: AdminService = Depends(get_admin_service),
) -> AdminCheckoutLinkResponse:
    try:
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
    return response
