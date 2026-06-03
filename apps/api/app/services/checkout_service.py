from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.adapters.email import EmailAdapter, EmailMessage
from app.adapters.payment import (
    CheckoutSessionRequest,
    PaymentAdapter,
    PaymentWebhookVerificationError,
    VerifiedPaymentEvent,
)
from app.db.models.checkout import CheckoutSession, Email, Order
from app.db.models.customers import Customer
from app.db.models.pricing import KitLineItem, KitPriceSnapshot
from app.db.models.projects import Project
from app.db.models.properties import Property
from app.db.models.proposal import Proposal
from app.schemas.checkout import (
    CheckoutPropertyInput,
    CheckoutSessionCreateRequest,
    CheckoutSessionResponse,
    CheckoutStatusResponse,
    PaymentWebhookResponse,
)
from app.schemas.orders import (
    EmailResponse,
    OrderCustomerResponse,
    OrderLineItemResponse,
    OrderPropertyResponse,
    OrderResponse,
)
from app.services.event_service import EventService


class CheckoutError(Exception):
    pass


class CheckoutNotFoundError(Exception):
    pass


class OrderNotFoundError(Exception):
    pass


class CheckoutService:
    def __init__(
        self,
        payment_adapter: PaymentAdapter,
        email_adapter: EmailAdapter,
        event_service: EventService | None = None,
    ) -> None:
        self._payments = payment_adapter
        self._emails = email_adapter
        self._events = event_service

    def create_checkout_session(
        self,
        db: Session,
        body: CheckoutSessionCreateRequest,
    ) -> CheckoutSessionResponse:
        project = db.get(Project, body.project_id)
        if project is None:
            raise CheckoutNotFoundError("Project not found.")

        snapshot = db.get(KitPriceSnapshot, body.kit_price_snapshot_id)
        if snapshot is None or snapshot.project_id != project.id:
            raise CheckoutNotFoundError("Kit price snapshot not found for project.")
        if snapshot.status not in {"draft", "checkout_started"}:
            raise CheckoutError(f"Snapshot status is {snapshot.status}.")
        if self._is_expired(snapshot.expires_at):
            snapshot.status = "expired"
            self._record_event(db, "checkout_blocked", project_id=project.id, reason="snapshot_expired")
            raise CheckoutError("Price snapshot expired.")
        if snapshot.status == "checkout_started":
            existing_checkout = self._latest_reusable_checkout(db, snapshot.id)
            if existing_checkout is not None:
                return self._checkout_response(existing_checkout)

        customer = self._upsert_customer(db, project, body)
        prop = self._upsert_property(db, project, customer, body.property)
        checkout_id = uuid.uuid4()
        provider_result = self._payments.create_checkout_session(
            CheckoutSessionRequest(
                checkout_session_id=str(checkout_id),
                project_id=str(project.id),
                kit_price_snapshot_id=str(snapshot.id),
                customer_email=customer.email or body.customer.email,
                amount_cents=snapshot.total_cents,
                currency=snapshot.currency,
                expires_at=snapshot.expires_at,
                metadata={
                    "success_url": "configured-by-provider",
                    "cancel_url": "configured-by-provider",
                },
            )
        )
        row = CheckoutSession(
            id=checkout_id,
            project_id=project.id,
            customer_id=customer.id,
            property_id=prop.id,
            kit_price_snapshot_id=snapshot.id,
            provider=provider_result.provider,
            provider_session_id=provider_result.provider_session_id,
            status="created",
            checkout_url=provider_result.checkout_url,
            amount_cents=snapshot.total_cents,
            currency=snapshot.currency,
            raw_provider_metadata_json=provider_result.raw_metadata,
            provider_event_ids_json=[],
            expires_at=provider_result.expires_at,
        )
        db.add(row)
        snapshot.status = "checkout_started"
        project.customer_id = customer.id
        project.property_id = prop.id
        project.status = "checkout_started"
        project.current_step = "checkout"
        self._record_event(
            db,
            "checkout_session_created",
            project_id=project.id,
            checkout_session_id=checkout_id,
            kit_price_snapshot_id=snapshot.id,
            total_cents=snapshot.total_cents,
            currency=snapshot.currency,
        )
        db.flush()
        return self._checkout_response(row)

    def handle_payment_webhook(
        self,
        db: Session,
        *,
        provider: str,
        headers: dict[str, str],
        raw_body: bytes,
    ) -> PaymentWebhookResponse:
        if provider != self._payments.get_provider_name():
            raise PaymentWebhookVerificationError("Unsupported payment provider.")

        event = self._payments.verify_webhook(headers, raw_body)
        checkout = (
            db.query(CheckoutSession)
            .filter(
                CheckoutSession.provider == event.provider,
                CheckoutSession.provider_session_id == event.provider_session_id,
            )
            .one_or_none()
        )
        if checkout is None:
            raise CheckoutNotFoundError("Checkout session not found.")

        order = self._order_for_checkout(db, checkout.id)
        if self._already_processed(checkout, event.event_id):
            return PaymentWebhookResponse(
                accepted=True,
                checkout_session_id=checkout.id,
                status=checkout.status,
                order_id=order.id if order else None,
            )

        self._mark_event_processed(checkout, event)
        if event.status in {"failed", "cancelled", "expired"}:
            checkout.status = event.status
            checkout.failure_reason = f"Payment provider reported {event.status}."
            db.flush()
            return PaymentWebhookResponse(
                accepted=True,
                checkout_session_id=checkout.id,
                status=checkout.status,
                order_id=None,
            )

        if event.status != "paid":
            checkout.failure_reason = f"Ignored unsupported payment status {event.status}."
            db.flush()
            return PaymentWebhookResponse(
                accepted=True,
                checkout_session_id=checkout.id,
                status=checkout.status,
                order_id=order.id if order else None,
            )

        if order is not None:
            checkout.status = "paid"
            checkout.provider_payment_reference = event.payment_reference
            db.flush()
            return PaymentWebhookResponse(
                accepted=True,
                checkout_session_id=checkout.id,
                status=checkout.status,
                order_id=order.id,
            )

        snapshot = db.get(KitPriceSnapshot, checkout.kit_price_snapshot_id)
        if snapshot is None:
            raise CheckoutNotFoundError("Kit price snapshot not found.")
        if not self._matches_checkout_amount(checkout, snapshot, event):
            checkout.status = "failed"
            checkout.failure_reason = "Payment amount or currency did not match checkout session."
            self._record_event(
                db,
                "payment_mismatch",
                project_id=checkout.project_id,
                checkout_session_id=checkout.id,
                expected_amount_cents=checkout.amount_cents,
                received_amount_cents=event.amount_cents,
                expected_currency=checkout.currency,
                received_currency=event.currency,
            )
            db.flush()
            return PaymentWebhookResponse(
                accepted=True,
                checkout_session_id=checkout.id,
                status=checkout.status,
                order_id=None,
            )

        if self._is_expired(checkout.expires_at):
            checkout.status = "expired"
            checkout.failure_reason = "Checkout session expired before paid webhook."
            db.flush()
            return PaymentWebhookResponse(
                accepted=True,
                checkout_session_id=checkout.id,
                status=checkout.status,
                order_id=None,
            )

        order = self._create_paid_order(db, checkout, snapshot, event)
        self._send_order_confirmation(db, order)
        db.flush()
        return PaymentWebhookResponse(
            accepted=True,
            checkout_session_id=checkout.id,
            status=checkout.status,
            order_id=order.id,
        )

    def get_checkout_status(self, db: Session, checkout_session_id: uuid.UUID) -> CheckoutStatusResponse:
        checkout = db.get(CheckoutSession, checkout_session_id)
        if checkout is None:
            raise CheckoutNotFoundError("Checkout session not found.")
        order = self._order_for_checkout(db, checkout.id)
        return CheckoutStatusResponse(
            checkout_session_id=checkout.id,
            project_id=checkout.project_id,
            kit_price_snapshot_id=checkout.kit_price_snapshot_id,
            status=checkout.status,
            amount_cents=checkout.amount_cents,
            currency=checkout.currency,
            provider=checkout.provider,
            order_id=order.id if order else None,
            failure_reason=checkout.failure_reason,
        )

    def get_order(self, db: Session, order_id: uuid.UUID) -> OrderResponse:
        order = db.get(Order, order_id)
        if order is None:
            raise OrderNotFoundError("Order not found.")
        return self._order_response(db, order)

    def list_order_emails(self, db: Session, order_id: uuid.UUID) -> list[EmailResponse]:
        order = db.get(Order, order_id)
        if order is None:
            raise OrderNotFoundError("Order not found.")
        rows = (
            db.query(Email)
            .filter(Email.order_id == order.id)
            .order_by(Email.created_at.asc())
            .all()
        )
        return [self._email_response(row) for row in rows]

    def resend_order_confirmation(self, db: Session, order_id: uuid.UUID) -> EmailResponse:
        order = db.get(Order, order_id)
        if order is None:
            raise OrderNotFoundError("Order not found.")
        email = self._send_order_confirmation(db, order)
        db.flush()
        db.refresh(email)
        return self._email_response(email)

    def _create_paid_order(
        self,
        db: Session,
        checkout: CheckoutSession,
        snapshot: KitPriceSnapshot,
        event: VerifiedPaymentEvent,
    ) -> Order:
        paid_at = self._as_utc(event.occurred_at)
        order = Order(
            order_number=self._generate_order_number(),
            project_id=checkout.project_id,
            customer_id=checkout.customer_id,
            property_id=checkout.property_id,
            proposal_id=snapshot.proposal_id,
            kit_price_snapshot_id=snapshot.id,
            checkout_session_id=checkout.id,
            payment_provider=event.provider,
            payment_provider_reference=event.payment_reference,
            payment_status="paid",
            fulfillment_status="new",
            total_cents=snapshot.total_cents,
            currency=snapshot.currency,
            paid_at=paid_at,
        )
        db.add(order)
        checkout.status = "paid"
        checkout.provider_payment_reference = event.payment_reference
        checkout.failure_reason = None
        snapshot.status = "paid"
        project = db.get(Project, checkout.project_id)
        if project is not None:
            project.status = "paid"
            project.current_step = "confirmation"
            project.completed_at = paid_at
        self._record_event(
            db,
            "order_paid",
            project_id=checkout.project_id,
            checkout_session_id=checkout.id,
            order_number=order.order_number,
            total_cents=order.total_cents,
            currency=order.currency,
        )
        db.flush()
        return order

    def _send_order_confirmation(self, db: Session, order: Order) -> Email:
        customer = db.get(Customer, order.customer_id)
        if customer is None or not customer.email:
            raise CheckoutError("Paid order is missing customer email.")

        payload = self._confirmation_payload(db, order, customer)
        email = Email(
            project_id=order.project_id,
            order_id=order.id,
            customer_id=order.customer_id,
            kind="order_confirmation",
            recipient_email=customer.email,
            subject=f"Order {order.order_number} confirmed",
            provider=self._emails.get_provider_name(),
            status="queued",
            payload_json=payload,
        )
        db.add(email)
        db.flush()

        try:
            result = self._emails.send_email(
                EmailMessage(
                    to=email.recipient_email,
                    subject=email.subject,
                    template_key=email.kind,
                    template_data=payload,
                )
            )
            email.provider = result.provider
            email.provider_message_id = result.provider_message_id
            email.status = result.status
            email.error_message = result.error_message
            if result.status == "sent":
                email.sent_at = datetime.now(timezone.utc)
        except Exception as exc:  # noqa: BLE001 - email failures must persist without rolling back the order.
            email.status = "failed"
            email.error_message = str(exc)
        db.flush()
        db.refresh(email)
        return email

    def _confirmation_payload(self, db: Session, order: Order, customer: Customer) -> dict:
        proposal = db.get(Proposal, order.proposal_id)
        prop = db.get(Property, order.property_id)
        return {
            "order_number": order.order_number,
            "customer_full_name": customer.full_name,
            "selected_security_level": proposal.security_level if proposal else "unknown",
            "property_address": self._format_address(prop),
            "currency": order.currency,
            "total_paid_cents": order.total_cents,
            "line_items": [item.model_dump() for item in self._line_items(db, order.kit_price_snapshot_id)],
            "proposal_summary": proposal.summary_text if proposal else None,
            "next_steps": "Our team will contact you to coordinate installation and any remaining details.",
            "support_contact": "support@example.test",
        }

    def _order_response(self, db: Session, order: Order) -> OrderResponse:
        customer = db.get(Customer, order.customer_id)
        prop = db.get(Property, order.property_id)
        proposal = db.get(Proposal, order.proposal_id)
        latest_email = (
            db.query(Email)
            .filter(Email.order_id == order.id, Email.kind == "order_confirmation")
            .order_by(Email.created_at.desc())
            .first()
        )
        return OrderResponse(
            order_id=order.id,
            order_number=order.order_number,
            project_id=order.project_id,
            checkout_session_id=order.checkout_session_id,
            payment_status=order.payment_status,
            fulfillment_status=order.fulfillment_status,
            selected_security_level=proposal.security_level if proposal else "unknown",
            line_items=self._line_items(db, order.kit_price_snapshot_id),
            total_cents=order.total_cents,
            currency=order.currency,
            email_status=latest_email.status if latest_email else "not_attempted",
            customer=OrderCustomerResponse(
                full_name=customer.full_name if customer else None,
                email=customer.email if customer else None,
                phone=customer.phone if customer else None,
            ),
            property=OrderPropertyResponse(
                address_line1=prop.address_line1 if prop else None,
                address_line2=prop.address_line2 if prop else None,
                city=prop.city if prop else None,
                region=prop.region if prop else None,
                postal_code=prop.postal_code if prop else None,
                country=prop.country if prop else None,
            ),
            paid_at=order.paid_at,
        )

    def _line_items(self, db: Session, snapshot_id: uuid.UUID) -> list[OrderLineItemResponse]:
        rows = (
            db.query(KitLineItem)
            .filter(KitLineItem.kit_price_snapshot_id == snapshot_id)
            .order_by(KitLineItem.created_at.asc())
            .all()
        )
        return [
            OrderLineItemResponse(
                sku=row.sku,
                name=row.name,
                device_type=row.device_type,
                purpose=row.purpose,
                quantity=row.quantity,
                unit_price_cents=row.unit_price_cents,
                subtotal_cents=row.subtotal_cents,
            )
            for row in rows
        ]

    def _email_response(self, row: Email) -> EmailResponse:
        return EmailResponse(
            email_id=row.id,
            order_id=row.order_id,
            kind=row.kind,
            recipient_email=row.recipient_email,
            subject=row.subject,
            provider=row.provider,
            provider_message_id=row.provider_message_id,
            status=row.status,
            error_message=row.error_message,
            sent_at=row.sent_at,
            created_at=row.created_at,
        )

    def _checkout_response(self, row: CheckoutSession) -> CheckoutSessionResponse:
        return CheckoutSessionResponse(
            checkout_session_id=row.id,
            project_id=row.project_id,
            kit_price_snapshot_id=row.kit_price_snapshot_id,
            provider=row.provider,
            provider_session_id=row.provider_session_id,
            checkout_url=row.checkout_url,
            status=row.status,
            amount_cents=row.amount_cents,
            currency=row.currency,
            expires_at=row.expires_at,
        )

    def _upsert_customer(
        self,
        db: Session,
        project: Project,
        body: CheckoutSessionCreateRequest,
    ) -> Customer:
        customer = db.get(Customer, project.customer_id) if project.customer_id else None
        if customer is None:
            customer = Customer(source=project.entry_context)
            db.add(customer)
        customer.full_name = body.customer.full_name
        customer.email = body.customer.email
        customer.phone = body.customer.phone
        customer.preferred_contact_channel = "email"
        db.flush()
        return customer

    def _upsert_property(
        self,
        db: Session,
        project: Project,
        customer: Customer,
        body: CheckoutPropertyInput,
    ) -> Property:
        prop = db.get(Property, project.property_id) if project.property_id else None
        if prop is None:
            prop = Property(customer_id=customer.id)
            db.add(prop)
        prop.customer_id = customer.id
        prop.address_line1 = body.address_line1
        prop.address_line2 = body.address_line2
        prop.city = body.city
        prop.region = body.region
        prop.postal_code = body.postal_code
        prop.country = body.country
        db.flush()
        return prop

    def _matches_checkout_amount(
        self,
        checkout: CheckoutSession,
        snapshot: KitPriceSnapshot,
        event: VerifiedPaymentEvent,
    ) -> bool:
        return (
            event.amount_cents == checkout.amount_cents == snapshot.total_cents
            and event.currency == checkout.currency == snapshot.currency
        )

    def _order_for_checkout(self, db: Session, checkout_session_id: uuid.UUID) -> Order | None:
        return db.query(Order).filter(Order.checkout_session_id == checkout_session_id).one_or_none()

    def _latest_reusable_checkout(self, db: Session, snapshot_id: uuid.UUID) -> CheckoutSession | None:
        return (
            db.query(CheckoutSession)
            .filter(
                CheckoutSession.kit_price_snapshot_id == snapshot_id,
                CheckoutSession.status == "created",
            )
            .order_by(CheckoutSession.created_at.desc())
            .first()
        )

    def _already_processed(self, checkout: CheckoutSession, event_id: str) -> bool:
        return event_id in (checkout.provider_event_ids_json or [])

    def _mark_event_processed(self, checkout: CheckoutSession, event: VerifiedPaymentEvent) -> None:
        ids = list(checkout.provider_event_ids_json or [])
        ids.append(event.event_id)
        checkout.provider_event_ids_json = ids
        checkout.last_provider_event_id = event.event_id
        checkout.provider_payment_reference = event.payment_reference

    def _is_expired(self, value: datetime) -> bool:
        return self._as_utc(value) <= datetime.now(timezone.utc)

    def _as_utc(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _generate_order_number(self) -> str:
        return f"ORD-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:8].upper()}"

    def _format_address(self, prop: Property | None) -> str | None:
        if prop is None:
            return None
        parts = [
            prop.address_line1,
            prop.address_line2,
            prop.city,
            prop.region,
            prop.postal_code,
            prop.country,
        ]
        return ", ".join(part for part in parts if part)

    def _record_event(self, db: Session, event_name: str, *, project_id: uuid.UUID, **properties) -> None:
        if self._events is None:
            return
        self._events.record(
            db,
            event_name=event_name,
            project_id=project_id,
            properties={key: str(value) for key, value in properties.items()},
        )
