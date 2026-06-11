from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.adapters.payment import PaymentWebhookVerificationError
from app.deps import (
    AuthenticatedActor,
    ensure_project_context_access,
    get_checkout_service,
    get_db_session,
    get_optional_authenticated_actor,
    get_project_service,
)
from app.schemas.checkout import (
    CheckoutSessionCreateRequest,
    CheckoutSessionResponse,
    CheckoutStatusResponse,
    PaymentWebhookResponse,
)
from app.schemas.orders import EmailResponse, OrderResponse
from app.services.checkout_service import CheckoutError, CheckoutNotFoundError, CheckoutService, OrderNotFoundError
from app.services.project_service import ProjectNotFoundError, ProjectService

router = APIRouter(tags=["checkout"])


@router.post("/checkout-sessions", response_model=CheckoutSessionResponse)
def create_checkout_session(
    body: CheckoutSessionCreateRequest,
    actor: AuthenticatedActor | None = Depends(get_optional_authenticated_actor),
    x_entry_context: str | None = Header(default=None, alias="X-Entry-Context"),
    db: Session = Depends(get_db_session),
    checkout: CheckoutService = Depends(get_checkout_service),
    projects: ProjectService = Depends(get_project_service),
) -> CheckoutSessionResponse:
    try:
        project = projects.get(db, body.project_id)
        ensure_project_context_access(project, actor, x_entry_context)
        response = checkout.create_checkout_session(db, body)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CheckoutNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CheckoutError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.get("/checkout-sessions/{checkout_session_id}", response_model=CheckoutStatusResponse)
def get_checkout_status(
    checkout_session_id: UUID,
    db: Session = Depends(get_db_session),
    checkout: CheckoutService = Depends(get_checkout_service),
) -> CheckoutStatusResponse:
    try:
        return checkout.get_checkout_status(db, checkout_session_id)
    except CheckoutNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/webhooks/payments/{provider}", response_model=PaymentWebhookResponse)
async def payment_webhook(
    provider: str,
    request: Request,
    db: Session = Depends(get_db_session),
    checkout: CheckoutService = Depends(get_checkout_service),
) -> PaymentWebhookResponse:
    raw_body = await request.body()
    try:
        response = checkout.handle_payment_webhook(
            db,
            provider=provider,
            headers=dict(request.headers),
            raw_body=raw_body,
        )
    except PaymentWebhookVerificationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except CheckoutNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CheckoutError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: UUID,
    db: Session = Depends(get_db_session),
    checkout: CheckoutService = Depends(get_checkout_service),
) -> OrderResponse:
    try:
        return checkout.get_order(db, order_id)
    except OrderNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/orders/{order_id}/emails", response_model=list[EmailResponse])
def list_order_emails(
    order_id: UUID,
    db: Session = Depends(get_db_session),
    checkout: CheckoutService = Depends(get_checkout_service),
) -> list[EmailResponse]:
    try:
        return checkout.list_order_emails(db, order_id)
    except OrderNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/orders/{order_id}/emails/order-confirmation", response_model=EmailResponse)
def resend_order_confirmation(
    order_id: UUID,
    db: Session = Depends(get_db_session),
    checkout: CheckoutService = Depends(get_checkout_service),
) -> EmailResponse:
    try:
        response = checkout.resend_order_confirmation(db, order_id)
    except OrderNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CheckoutError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response
