from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.db.models.catalog import PriceCatalogItem, Product
from app.db.models.checkout import CheckoutSession, Email, Order
from app.db.models.customers import Customer
from app.db.models.floorplan_upload import FloorplanUpload
from app.db.models.planner_run import PlannerRun
from app.db.models.pricing import KitLineItem, KitPriceSnapshot
from app.db.models.projects import Project
from app.db.models.properties import Property
from app.db.models.proposal import Proposal
from app.db.models.review import Review
from app.schemas.admin import (
    AdminArtifactResponse,
    AdminAssistedProjectCreateRequest,
    AdminCatalogIssueResponse,
    AdminCatalogPriceCreateRequest,
    AdminCatalogPriceResponse,
    AdminCatalogProductCreateRequest,
    AdminCatalogProductResponse,
    AdminCatalogProductUpdateRequest,
    AdminCatalogResponse,
    AdminCheckoutLinkCreateRequest,
    AdminCheckoutLinkResponse,
    AdminCheckoutSessionSummary,
    AdminCustomerResponse,
    AdminFloorplanLinkResponse,
    AdminFulfillmentOrderListResponse,
    AdminFulfillmentOrderResponse,
    AdminOrderFloorplansResponse,
    AdminOrderPriceRevisionResponse,
    AdminFulfillmentUpdateResponse,
    AdminOrderDetailResponse,
    AdminOrderListResponse,
    AdminOrderSummaryResponse,
    AdminPlannerRunResponse,
    AdminProjectDetailResponse,
    AdminProjectListResponse,
    AdminProjectSummaryResponse,
    AdminPropertyResponse,
    AdminProposalResponse,
    AdminReviewResponse,
    AdminUploadResponse,
)
from app.schemas.checkout import CheckoutSessionCreateRequest
from app.schemas.orders import EmailResponse, OrderLineItemResponse
from app.services.artifact_service import ArtifactService
from app.services.checkout_service import CheckoutError, CheckoutService, OrderNotFoundError
from app.services.event_service import EventService

FULFILLMENT_STATUSES = {
    "new",
    "processing",
    "ready_to_schedule",
    "scheduled",
    "fulfilled",
    "cancelled",
}


class AdminNotFoundError(Exception):
    pass


class AdminConflictError(Exception):
    pass


class AdminService:
    def __init__(
        self,
        checkout_service: CheckoutService,
        event_service: EventService,
        artifact_service: ArtifactService,
    ) -> None:
        self._checkout = checkout_service
        self._events = event_service
        self._artifacts = artifact_service

    def list_orders(self, db: Session) -> AdminOrderListResponse:
        rows = (
            db.query(Order)
            .filter(Order.payment_status == "paid")
            .order_by(Order.paid_at.desc())
            .all()
        )
        return AdminOrderListResponse(orders=[self._order_summary(db, row) for row in rows])

    def list_fulfillment_orders(
        self,
        db: Session,
        *,
        fulfillment_status: str | None = None,
    ) -> AdminFulfillmentOrderListResponse:
        query = db.query(Order).filter(Order.payment_status == "paid")
        if fulfillment_status:
            query = query.filter(Order.fulfillment_status == fulfillment_status)
        rows = query.order_by(Order.paid_at.desc()).all()
        return AdminFulfillmentOrderListResponse(
            orders=[self._fulfillment_order_response(db, row) for row in rows]
        )

    def list_catalog(
        self,
        db: Session,
        *,
        currency: str | None = None,
    ) -> AdminCatalogResponse:
        rows = db.query(Product).order_by(Product.device_type.asc(), Product.sku.asc()).all()
        return AdminCatalogResponse(
            products=[self._catalog_product_response(db, row, currency=currency) for row in rows],
            issues=self._catalog_issues(db, currency=currency),
        )

    def create_catalog_product(
        self,
        db: Session,
        body: AdminCatalogProductCreateRequest,
        *,
        actor_identifier: str,
    ) -> AdminCatalogProductResponse:
        sku = body.sku.strip()
        if db.query(Product).filter(Product.sku == sku).one_or_none() is not None:
            raise AdminConflictError(f"Product SKU '{sku}' already exists.")

        product = Product(
            sku=sku,
            device_type=body.device_type.strip(),
            name=body.name.strip(),
            description=body.description,
            category=body.category.strip(),
            active=body.active,
        )
        db.add(product)
        db.flush()

        if body.unit_price_cents is not None:
            db.add(
                PriceCatalogItem(
                    product_id=product.id,
                    currency=(body.currency or "EUR").upper(),
                    unit_price_cents=body.unit_price_cents,
                    effective_from=datetime.now(timezone.utc),
                    active=True,
                )
            )

        self._events.record(
            db,
            event_name="admin_catalog_product_created",
            properties={
                "actor": actor_identifier,
                "product_id": str(product.id),
                "sku": product.sku,
                "device_type": product.device_type,
            },
        )
        db.flush()
        return self._catalog_product_response(db, product, currency=body.currency)

    def update_catalog_product(
        self,
        db: Session,
        product_id: uuid.UUID,
        body: AdminCatalogProductUpdateRequest,
        *,
        actor_identifier: str,
    ) -> AdminCatalogProductResponse:
        product = db.get(Product, product_id)
        if product is None:
            raise AdminNotFoundError("Product not found.")

        changes: dict[str, str | bool | None] = {}
        fields = body.model_fields_set
        if "sku" in fields and body.sku is not None:
            sku = body.sku.strip()
            existing = db.query(Product).filter(Product.sku == sku, Product.id != product.id).one_or_none()
            if existing is not None:
                raise AdminConflictError(f"Product SKU '{sku}' already exists.")
            changes["sku"] = sku
            product.sku = sku
        if "device_type" in fields and body.device_type is not None:
            changes["device_type"] = body.device_type.strip()
            product.device_type = body.device_type.strip()
        if "name" in fields and body.name is not None:
            changes["name"] = body.name.strip()
            product.name = body.name.strip()
        if "description" in fields:
            changes["description"] = body.description
            product.description = body.description
        if "category" in fields and body.category is not None:
            changes["category"] = body.category.strip()
            product.category = body.category.strip()
        if "active" in fields and body.active is not None:
            changes["active"] = body.active
            product.active = body.active

        self._events.record(
            db,
            event_name="admin_catalog_product_updated",
            properties={
                "actor": actor_identifier,
                "product_id": str(product.id),
                "sku": product.sku,
                "changes": changes,
            },
        )
        db.flush()
        return self._catalog_product_response(db, product)

    def create_catalog_price(
        self,
        db: Session,
        product_id: uuid.UUID,
        body: AdminCatalogPriceCreateRequest,
        *,
        actor_identifier: str,
    ) -> AdminCatalogProductResponse:
        product = db.get(Product, product_id)
        if product is None:
            raise AdminNotFoundError("Product not found.")

        currency = body.currency.upper()
        effective_from = body.effective_from or datetime.now(timezone.utc)
        previous_prices = (
            db.query(PriceCatalogItem)
            .filter(
                PriceCatalogItem.product_id == product.id,
                PriceCatalogItem.currency == currency,
                PriceCatalogItem.active.is_(True),
            )
            .all()
        )
        for row in previous_prices:
            row.active = False
            if row.effective_to is None:
                row.effective_to = effective_from

        price = PriceCatalogItem(
            product_id=product.id,
            currency=currency,
            unit_price_cents=body.unit_price_cents,
            effective_from=effective_from,
            active=True,
        )
        db.add(price)
        self._events.record(
            db,
            event_name="admin_catalog_price_created",
            properties={
                "actor": actor_identifier,
                "product_id": str(product.id),
                "sku": product.sku,
                "currency": currency,
                "unit_price_cents": body.unit_price_cents,
                "replaced_price_ids": [str(row.id) for row in previous_prices],
            },
        )
        db.flush()
        return self._catalog_product_response(db, product, currency=currency)

    def get_order(self, db: Session, order_id: uuid.UUID) -> AdminOrderDetailResponse:
        order = db.get(Order, order_id)
        if order is None:
            raise AdminNotFoundError("Order not found.")
        return self._order_detail(db, order)

    def update_fulfillment_status(
        self,
        db: Session,
        order_id: uuid.UUID,
        *,
        fulfillment_status: str,
        actor_identifier: str,
    ) -> AdminFulfillmentUpdateResponse:
        if fulfillment_status not in FULFILLMENT_STATUSES:
            allowed = ", ".join(sorted(FULFILLMENT_STATUSES))
            raise AdminConflictError(f"Fulfillment status must be one of: {allowed}.")

        order = db.get(Order, order_id)
        if order is None:
            raise AdminNotFoundError("Order not found.")

        previous = order.fulfillment_status
        order.fulfillment_status = fulfillment_status
        event = self._events.record(
            db,
            event_name="admin_fulfillment_status_updated",
            project_id=order.project_id,
            customer_id=order.customer_id,
            properties={
                "order_id": str(order.id),
                "order_number": order.order_number,
                "previous_fulfillment_status": previous,
                "fulfillment_status": fulfillment_status,
                "actor": actor_identifier,
            },
        )
        db.flush()
        return AdminFulfillmentUpdateResponse(
            order_id=order.id,
            previous_fulfillment_status=previous,
            fulfillment_status=order.fulfillment_status,
            audit_event_id=event.id,
        )

    def resend_order_confirmation(self, db: Session, order_id: uuid.UUID) -> EmailResponse:
        try:
            return self._checkout.resend_order_confirmation(db, order_id)
        except OrderNotFoundError as exc:
            raise AdminNotFoundError("Order not found.") from exc
        except CheckoutError as exc:
            raise AdminConflictError(str(exc)) from exc

    def list_projects(
        self,
        db: Session,
        *,
        status: str | None = None,
        entry_context: str | None = None,
    ) -> AdminProjectListResponse:
        query = db.query(Project)
        if status:
            query = query.filter(Project.status == status)
        if entry_context:
            query = query.filter(Project.entry_context == entry_context)
        rows = query.order_by(Project.created_at.desc()).all()
        return AdminProjectListResponse(projects=[self._project_summary(db, row) for row in rows])

    def get_project(self, db: Session, project_id: uuid.UUID) -> AdminProjectDetailResponse:
        project = db.get(Project, project_id)
        if project is None:
            raise AdminNotFoundError("Project not found.")
        return self._project_detail(db, project)

    def create_assisted_project(
        self,
        db: Session,
        body: AdminAssistedProjectCreateRequest,
        *,
        actor_identifier: str,
    ) -> AdminProjectDetailResponse:
        customer = Customer(
            full_name=body.customer.full_name,
            email=body.customer.email,
            phone=body.customer.phone,
            preferred_contact_channel="email",
            source="assisted_sales",
        )
        db.add(customer)
        db.flush()

        prop = Property(
            customer_id=customer.id,
            property_type=body.property_type,
            occupancy_type=body.occupancy_type,
            objective=body.objective,
            city_area=body.city_area,
            address_line1=body.property.address_line1,
            address_line2=body.property.address_line2,
            city=body.property.city,
            region=body.property.region,
            postal_code=body.property.postal_code,
            country=body.property.country,
        )
        db.add(prop)
        db.flush()

        project = Project(
            customer_id=customer.id,
            property_id=prop.id,
            entry_context="assisted_sales",
            status="started",
            current_step="upload",
        )
        db.add(project)
        db.flush()
        self._events.record(
            db,
            event_name="admin_assisted_project_created",
            project_id=project.id,
            customer_id=customer.id,
            properties={"actor": actor_identifier},
        )
        db.flush()
        return self._project_detail(db, project)

    def create_checkout_link(
        self,
        db: Session,
        project_id: uuid.UUID,
        body: AdminCheckoutLinkCreateRequest,
        *,
        actor_identifier: str,
    ) -> AdminCheckoutLinkResponse:
        project = db.get(Project, project_id)
        if project is None:
            raise AdminNotFoundError("Project not found.")

        existing_paid_order = db.query(Order).filter(Order.project_id == project.id).one_or_none()
        if existing_paid_order is not None:
            raise AdminConflictError("Paid projects cannot receive another checkout link.")

        customer = db.get(Customer, project.customer_id) if project.customer_id else None
        prop = db.get(Property, project.property_id) if project.property_id else None
        if customer is None or not customer.full_name or not customer.email:
            raise AdminConflictError("Project needs customer name and email before checkout.")
        if prop is None or not prop.address_line1:
            raise AdminConflictError("Project needs a service address before checkout.")

        snapshot = self._eligible_snapshot(db, project.id, body.kit_price_snapshot_id)
        checkout = self._checkout.create_checkout_session(
            db,
            CheckoutSessionCreateRequest(
                project_id=project.id,
                kit_price_snapshot_id=snapshot.id,
                customer={
                    "full_name": customer.full_name,
                    "email": customer.email,
                    "phone": customer.phone,
                },
                property={
                    "address_line1": prop.address_line1,
                    "address_line2": prop.address_line2,
                    "city": prop.city,
                    "region": prop.region,
                    "postal_code": prop.postal_code,
                    "country": prop.country,
                },
            ),
        )
        self._events.record(
            db,
            event_name="admin_checkout_link_created",
            project_id=project.id,
            customer_id=customer.id,
            properties={
                "actor": actor_identifier,
                "kit_price_snapshot_id": str(snapshot.id),
                "checkout_session_id": str(checkout.checkout_session_id),
            },
        )
        db.flush()
        return AdminCheckoutLinkResponse(checkout=checkout)

    def _eligible_snapshot(
        self,
        db: Session,
        project_id: uuid.UUID,
        snapshot_id: uuid.UUID | None,
    ) -> KitPriceSnapshot:
        query = db.query(KitPriceSnapshot).filter(KitPriceSnapshot.project_id == project_id)
        if snapshot_id is not None:
            snapshot = query.filter(KitPriceSnapshot.id == snapshot_id).one_or_none()
        else:
            snapshot = (
                query.filter(KitPriceSnapshot.status.in_(("draft", "checkout_started")))
                .order_by(KitPriceSnapshot.created_at.desc())
                .first()
            )
        if snapshot is None:
            raise AdminConflictError("No eligible draft price snapshot exists for this project.")
        if snapshot.status not in {"draft", "checkout_started"}:
            raise AdminConflictError(f"Snapshot status is {snapshot.status}.")
        return snapshot

    def _order_summary(self, db: Session, order: Order) -> AdminOrderSummaryResponse:
        customer = db.get(Customer, order.customer_id)
        proposal = db.get(Proposal, order.proposal_id)
        latest_email = self._latest_confirmation_email(db, order.id)
        return AdminOrderSummaryResponse(
            order_id=order.id,
            order_number=order.order_number,
            project_id=order.project_id,
            payment_status=order.payment_status,
            fulfillment_status=order.fulfillment_status,
            selected_security_level=proposal.security_level if proposal else "unknown",
            total_cents=order.total_cents,
            currency=order.currency,
            paid_at=order.paid_at,
            customer=self._customer_response(customer),
            email_status=latest_email.status if latest_email else "not_attempted",
            latest_email_error=latest_email.error_message if latest_email else None,
        )

    def _order_detail(self, db: Session, order: Order) -> AdminOrderDetailResponse:
        prop = db.get(Property, order.property_id)
        base = self._order_summary(db, order)
        paid_line_items = self._line_items(db, order.kit_price_snapshot_id)
        effective_snapshot_id = order.active_kit_price_snapshot_id or order.kit_price_snapshot_id
        effective_line_items = (
            self._line_items(db, effective_snapshot_id)
            if effective_snapshot_id != order.kit_price_snapshot_id
            else paid_line_items
        )
        revised_total = order.revised_total_cents or order.total_cents
        return AdminOrderDetailResponse(
            **base.model_dump(),
            checkout_session_id=order.checkout_session_id,
            proposal_id=order.proposal_id,
            kit_price_snapshot_id=order.kit_price_snapshot_id,
            payment_provider=order.payment_provider,
            payment_provider_reference=order.payment_provider_reference,
            property=self._property_response(prop),
            line_items=effective_line_items,
            paid_line_items=paid_line_items,
            price_revision=AdminOrderPriceRevisionResponse(
                price_revision_status=order.price_revision_status,
                paid_total_cents=order.total_cents,
                revised_total_cents=revised_total,
                price_delta_cents=revised_total - order.total_cents,
                currency=order.currency,
                line_items=effective_line_items,
            ),
            floorplans=self._order_floorplans(db, order),
            artifacts=[self._artifact_response(row) for row in self._project_artifacts(db, order.project_id)],
            email_attempts=[self._email_response(row) for row in self._emails_for_order(db, order.id)],
        )

    def _fulfillment_order_response(self, db: Session, order: Order) -> AdminFulfillmentOrderResponse:
        base = self._order_summary(db, order)
        prop = db.get(Property, order.property_id)
        return AdminFulfillmentOrderResponse(
            **base.model_dump(),
            property=self._property_response(prop),
            line_items=self._line_items(db, order.kit_price_snapshot_id),
            checkout_session_id=order.checkout_session_id,
            kit_price_snapshot_id=order.kit_price_snapshot_id,
        )

    def _catalog_product_response(
        self,
        db: Session,
        product: Product,
        *,
        currency: str | None = None,
    ) -> AdminCatalogProductResponse:
        active_prices = self._active_prices_for_product(db, product.id, currency=currency)
        latest_price = self._latest_price_for_product(db, product.id, currency=currency)
        if not product.active:
            status = "inactive"
        elif not active_prices:
            status = "missing_price"
        else:
            status = "ready"
        return AdminCatalogProductResponse(
            product_id=product.id,
            sku=product.sku,
            device_type=product.device_type,
            name=product.name,
            description=product.description,
            category=product.category,
            active=product.active,
            active_prices=[self._price_response(row) for row in active_prices],
            latest_price=self._price_response(latest_price) if latest_price else None,
            catalog_status=status,
            created_at=product.created_at,
            updated_at=product.updated_at,
        )

    def _price_response(self, row: PriceCatalogItem) -> AdminCatalogPriceResponse:
        return AdminCatalogPriceResponse(
            price_catalog_item_id=row.id,
            product_id=row.product_id,
            currency=row.currency,
            unit_price_cents=row.unit_price_cents,
            effective_from=row.effective_from,
            effective_to=row.effective_to,
            active=row.active,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _active_prices_for_product(
        self,
        db: Session,
        product_id: uuid.UUID,
        *,
        currency: str | None = None,
    ) -> list[PriceCatalogItem]:
        rows = (
            db.query(PriceCatalogItem)
            .filter(PriceCatalogItem.product_id == product_id, PriceCatalogItem.active.is_(True))
            .order_by(PriceCatalogItem.currency.asc(), PriceCatalogItem.effective_from.desc())
            .all()
        )
        currency_filter = currency.upper() if currency else None
        now = datetime.now(timezone.utc)
        return [
            row
            for row in rows
            if (currency_filter is None or row.currency == currency_filter)
            and self._as_utc(row.effective_from) <= now
            and (row.effective_to is None or self._as_utc(row.effective_to) > now)
        ]

    def _latest_price_for_product(
        self,
        db: Session,
        product_id: uuid.UUID,
        *,
        currency: str | None = None,
    ) -> PriceCatalogItem | None:
        query = db.query(PriceCatalogItem).filter(PriceCatalogItem.product_id == product_id)
        if currency:
            query = query.filter(PriceCatalogItem.currency == currency.upper())
        return query.order_by(PriceCatalogItem.effective_from.desc(), PriceCatalogItem.created_at.desc()).first()

    def _catalog_issues(self, db: Session, *, currency: str | None = None) -> list[AdminCatalogIssueResponse]:
        products = db.query(Product).filter(Product.active.is_(True)).all()
        issues: list[AdminCatalogIssueResponse] = []
        by_device_type: dict[str, list[Product]] = {}
        for product in products:
            by_device_type.setdefault(product.device_type, []).append(product)
            if not self._active_prices_for_product(db, product.id, currency=currency):
                issues.append(
                    AdminCatalogIssueResponse(
                        severity="error",
                        code="missing_active_price",
                        message=f"{product.sku} has no active price.",
                        product_id=product.id,
                        device_type=product.device_type,
                    )
                )

        for device_type, rows in sorted(by_device_type.items()):
            if len(rows) > 1:
                issues.append(
                    AdminCatalogIssueResponse(
                        severity="error",
                        code="multiple_active_products",
                        message=f"{len(rows)} active products map planner device type '{device_type}'.",
                        device_type=device_type,
                    )
                )
        return issues

    def _as_utc(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _project_summary(self, db: Session, project: Project) -> AdminProjectSummaryResponse:
        customer = db.get(Customer, project.customer_id) if project.customer_id else None
        prop = db.get(Property, project.property_id) if project.property_id else None
        latest_upload = self._latest_upload(db, project.id)
        latest_run = self._latest_planner_run(db, project.id)
        latest_checkout = self._latest_checkout(db, project.id)
        order = db.query(Order).filter(Order.project_id == project.id).one_or_none()
        proposal_count = db.query(Proposal).filter(Proposal.project_id == project.id).count()
        return AdminProjectSummaryResponse(
            project_id=project.id,
            status=project.status,
            current_step=project.current_step,
            entry_context=project.entry_context,
            selected_proposal_id=project.selected_proposal_id,
            selected_security_level=project.selected_security_level,
            created_at=project.created_at,
            updated_at=project.updated_at,
            customer=self._customer_response(customer) if customer else None,
            property=self._property_response(prop) if prop else None,
            latest_upload=self._upload_response(latest_upload) if latest_upload else None,
            latest_planner_run=self._planner_run_response(latest_run) if latest_run else None,
            proposal_count=proposal_count,
            latest_checkout_session=self._checkout_response(latest_checkout) if latest_checkout else None,
            order=self._order_summary(db, order) if order else None,
        )

    def _project_detail(self, db: Session, project: Project) -> AdminProjectDetailResponse:
        base = self._project_summary(db, project)
        uploads = self._uploads(db, project.id)
        runs = self._planner_runs(db, project.id)
        artifacts = self._project_artifacts(db, project.id)
        proposals = self._proposals(db, project.id)
        checkouts = self._checkout_sessions(db, project.id)
        order = db.query(Order).filter(Order.project_id == project.id).one_or_none()
        return AdminProjectDetailResponse(
            **base.model_dump(),
            uploads=[self._upload_response(row) for row in uploads],
            planner_runs=[self._planner_run_response(row) for row in runs],
            artifacts=[self._artifact_response(row) for row in artifacts],
            review=self._review_response(self._latest_review(db, project.id)),
            proposals=[self._proposal_response(row) for row in proposals],
            checkout_sessions=[self._checkout_response(row) for row in checkouts],
            email_attempts=[self._email_response(row) for row in self._emails_for_order(db, order.id)] if order else [],
        )

    def _customer_response(self, row: Customer | None) -> AdminCustomerResponse:
        return AdminCustomerResponse(
            customer_id=row.id if row else None,
            full_name=row.full_name if row else None,
            email=row.email if row else None,
            phone=row.phone if row else None,
            preferred_contact_channel=row.preferred_contact_channel if row else None,
            source=row.source if row else None,
        )

    def _property_response(self, row: Property | None) -> AdminPropertyResponse:
        return AdminPropertyResponse(
            property_id=row.id if row else None,
            property_type=row.property_type if row else None,
            occupancy_type=row.occupancy_type if row else None,
            objective=row.objective if row else None,
            city_area=row.city_area if row else None,
            address_line1=row.address_line1 if row else None,
            address_line2=row.address_line2 if row else None,
            city=row.city if row else None,
            region=row.region if row else None,
            postal_code=row.postal_code if row else None,
            country=row.country if row else None,
        )

    def _upload_response(self, row: FloorplanUpload) -> AdminUploadResponse:
        return AdminUploadResponse(
            floorplan_upload_id=row.id,
            original_filename=row.original_filename,
            mime_type=row.mime_type,
            file_size_bytes=row.file_size_bytes,
            validation_status=row.validation_status,
            validation_error=row.validation_error,
            storage_uri=row.storage_uri,
            preview_storage_uri=row.preview_storage_uri,
            created_at=row.created_at,
        )

    def _planner_run_response(self, row: PlannerRun) -> AdminPlannerRunResponse:
        return AdminPlannerRunResponse(
            planner_run_id=row.id,
            floorplan_upload_id=row.floorplan_upload_id,
            status=row.status,
            phase=row.phase,
            progress=row.progress,
            pipeline_version=row.pipeline_version,
            planner_version=row.planner_version,
            error_code=row.error_code,
            error_message=row.error_message,
            started_at=row.started_at,
            finished_at=row.finished_at,
            duration_ms=row.duration_ms,
            created_at=row.created_at,
        )

    def _artifact_response(self, row: Artifact) -> AdminArtifactResponse:
        return AdminArtifactResponse(
            artifact_id=row.id,
            planner_run_id=row.planner_run_id,
            kind=row.kind,
            storage_uri=row.storage_uri,
            url=self._artifacts.public_url(row),
            mime_type=row.mime_type,
            metadata=row.metadata_json,
            created_at=row.created_at,
        )

    def _floorplan_link(self, row: Artifact | None, *, label: str) -> AdminFloorplanLinkResponse | None:
        if row is None:
            return None
        return AdminFloorplanLinkResponse(
            artifact_id=row.id,
            label=label,
            kind=row.kind,
            url=self._artifacts.public_url(row),
            mime_type=row.mime_type,
        )

    def _order_floorplans(self, db: Session, order: Order) -> AdminOrderFloorplansResponse:
        order_proposal = db.get(Proposal, order.proposal_id)
        security_level = order_proposal.security_level if order_proposal else None
        review = self._effective_review(db, order, order_proposal)
        run = None
        if review is not None and review.planner_run_id:
            run = db.get(PlannerRun, review.planner_run_id)
        if run is None and order_proposal is not None:
            run = db.get(PlannerRun, order_proposal.planner_run_id)
        upload = (
            db.get(FloorplanUpload, run.floorplan_upload_id)
            if run is not None and run.floorplan_upload_id
            else self._latest_upload(db, order.project_id)
        )

        source = "manual" if run is not None and run.pipeline_version == "drawn" else "uploaded"

        original = self._artifact_for_upload(db, upload)
        matrix_preview = self._matrix_preview_artifact(db, review)
        risk_overlay = self._risk_overlay_artifact(db, order.project_id, review)
        corrected = (
            db.get(Artifact, review.corrected_preview_artifact_id)
            if review and review.corrected_preview_artifact_id
            else None
        )
        final_with_devices = self._final_overlay_artifact(db, order.project_id, security_level, order_proposal)

        return AdminOrderFloorplansResponse(
            source=source,
            original=self._floorplan_link(original, label="Original floorplan"),
            matrix_preview=self._floorplan_link(matrix_preview, label="Generated matrix"),
            risk_overlay=self._floorplan_link(risk_overlay, label="Risk plan"),
            corrected=self._floorplan_link(corrected, label="Client-corrected floorplan"),
            final_with_devices=self._floorplan_link(final_with_devices, label="Approved device plan"),
        )

    def _effective_review(self, db: Session, order: Order, order_proposal: Proposal | None) -> Review | None:
        latest_approved = (
            db.query(Review)
            .filter(Review.project_id == order.project_id, Review.status == "approved")
            .order_by(Review.approved_at.desc(), Review.created_at.desc())
            .first()
        )
        if latest_approved is not None:
            return latest_approved
        if order_proposal is not None and order_proposal.review_id:
            review = db.get(Review, order_proposal.review_id)
            if review is not None:
                return review
        return self._latest_review(db, order.project_id)

    def _matrix_preview_artifact(self, db: Session, review: Review | None) -> Artifact | None:
        if review is None:
            return None
        if review.corrected_preview_artifact_id:
            corrected = db.get(Artifact, review.corrected_preview_artifact_id)
            if corrected is not None:
                return corrected
        if review.planner_run_id is None:
            return None
        return (
            db.query(Artifact)
            .filter(
                Artifact.project_id == review.project_id,
                Artifact.planner_run_id == review.planner_run_id,
                Artifact.kind == "review_preview",
            )
            .order_by(Artifact.created_at.desc())
            .first()
        )

    def _risk_overlay_artifact(
        self,
        db: Session,
        project_id: uuid.UUID,
        review: Review | None,
    ) -> Artifact | None:
        rows = (
            db.query(Artifact)
            .filter(Artifact.project_id == project_id, Artifact.kind == "risk_overlay")
            .order_by(Artifact.created_at.desc())
            .all()
        )
        if review is not None:
            for row in rows:
                if (row.metadata_json or {}).get("review_id") == str(review.id):
                    return row
        return rows[0] if rows else None

    def _final_overlay_artifact(
        self,
        db: Session,
        project_id: uuid.UUID,
        security_level: str | None,
        order_proposal: Proposal | None,
    ) -> Artifact | None:
        if security_level is not None:
            proposal = (
                db.query(Proposal)
                .filter(
                    Proposal.project_id == project_id,
                    Proposal.security_level == security_level,
                    Proposal.status == "ready",
                )
                .order_by(Proposal.created_at.desc())
                .first()
            )
            if proposal is not None and proposal.overlay_artifact_id:
                overlay = db.get(Artifact, proposal.overlay_artifact_id)
                if overlay is not None:
                    return overlay
        if order_proposal is not None and order_proposal.overlay_artifact_id:
            return db.get(Artifact, order_proposal.overlay_artifact_id)
        return None

    def _artifact_for_upload(self, db: Session, upload: FloorplanUpload | None) -> Artifact | None:
        if upload is None:
            return None

        query = db.query(Artifact).filter(Artifact.project_id == upload.project_id, Artifact.kind == "upload")
        if upload.checksum_sha256:
            exact = (
                query.filter(Artifact.checksum_sha256 == upload.checksum_sha256)
                .order_by(Artifact.created_at.desc())
                .first()
            )
            if exact is not None:
                return exact

        if upload.storage_uri:
            for row in query.order_by(Artifact.created_at.desc()).all():
                if upload.storage_uri in row.storage_uri:
                    return row

        return query.order_by(Artifact.created_at.desc()).first()

    def _review_response(self, row: Review | None) -> AdminReviewResponse | None:
        if row is None:
            return None
        alarm_panel_location = (
            row.alarm_panel_location_json if row.alarm_panel_location_json is not None else row.electric_board_json
        )
        return AdminReviewResponse(
            review_id=row.id,
            planner_run_id=row.planner_run_id,
            status=row.status,
            main_entry_json=row.main_entry_json,
            alarm_panel_location_json=alarm_panel_location,
            electric_board_json=alarm_panel_location,
            alarm_panel_criteria_json=row.alarm_panel_criteria_json,
            room_names_json=row.room_names_json,
            validation=row.validation_json,
            approved_artifact_id=row.approved_artifact_id,
            corrected_preview_artifact_id=row.corrected_preview_artifact_id,
            approved_at=row.approved_at,
            created_at=row.created_at,
        )

    def _proposal_response(self, row: Proposal) -> AdminProposalResponse:
        return AdminProposalResponse(
            proposal_id=row.id,
            planner_run_id=row.planner_run_id,
            review_id=row.review_id,
            security_level=row.security_level,
            status=row.status,
            summary_text=row.summary_text,
            device_counts=row.device_counts_json or {},
            total_devices=row.total_devices,
            overlay_artifact_id=row.overlay_artifact_id,
            proposal_artifact_id=row.proposal_artifact_id,
            report_artifact_id=row.report_artifact_id,
            error_message=row.error_message,
            created_at=row.created_at,
        )

    def _checkout_response(self, row: CheckoutSession) -> AdminCheckoutSessionSummary:
        return AdminCheckoutSessionSummary(
            checkout_session_id=row.id,
            kit_price_snapshot_id=row.kit_price_snapshot_id,
            status=row.status,
            checkout_url=row.checkout_url,
            amount_cents=row.amount_cents,
            currency=row.currency,
            provider=row.provider,
            provider_session_id=row.provider_session_id,
            failure_reason=row.failure_reason,
            created_at=row.created_at,
        )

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

    def _latest_confirmation_email(self, db: Session, order_id: uuid.UUID) -> Email | None:
        return (
            db.query(Email)
            .filter(Email.order_id == order_id, Email.kind == "order_confirmation")
            .order_by(Email.created_at.desc())
            .first()
        )

    def _emails_for_order(self, db: Session, order_id: uuid.UUID) -> list[Email]:
        return (
            db.query(Email)
            .filter(Email.order_id == order_id)
            .order_by(Email.created_at.asc())
            .all()
        )

    def _latest_upload(self, db: Session, project_id: uuid.UUID) -> FloorplanUpload | None:
        return (
            db.query(FloorplanUpload)
            .filter(FloorplanUpload.project_id == project_id)
            .order_by(FloorplanUpload.created_at.desc())
            .first()
        )

    def _uploads(self, db: Session, project_id: uuid.UUID) -> list[FloorplanUpload]:
        return (
            db.query(FloorplanUpload)
            .filter(FloorplanUpload.project_id == project_id)
            .order_by(FloorplanUpload.created_at.asc())
            .all()
        )

    def _latest_planner_run(self, db: Session, project_id: uuid.UUID) -> PlannerRun | None:
        return (
            db.query(PlannerRun)
            .filter(PlannerRun.project_id == project_id)
            .order_by(PlannerRun.created_at.desc())
            .first()
        )

    def _planner_runs(self, db: Session, project_id: uuid.UUID) -> list[PlannerRun]:
        return (
            db.query(PlannerRun)
            .filter(PlannerRun.project_id == project_id)
            .order_by(PlannerRun.created_at.asc())
            .all()
        )

    def _project_artifacts(self, db: Session, project_id: uuid.UUID) -> list[Artifact]:
        return (
            db.query(Artifact)
            .filter(Artifact.project_id == project_id)
            .order_by(Artifact.created_at.asc())
            .all()
        )

    def _latest_review(self, db: Session, project_id: uuid.UUID) -> Review | None:
        return (
            db.query(Review)
            .filter(Review.project_id == project_id)
            .order_by(Review.created_at.desc())
            .first()
        )

    def _proposals(self, db: Session, project_id: uuid.UUID) -> list[Proposal]:
        return (
            db.query(Proposal)
            .filter(Proposal.project_id == project_id)
            .order_by(Proposal.created_at.asc())
            .all()
        )

    def _latest_checkout(self, db: Session, project_id: uuid.UUID) -> CheckoutSession | None:
        return (
            db.query(CheckoutSession)
            .filter(CheckoutSession.project_id == project_id)
            .order_by(CheckoutSession.created_at.desc())
            .first()
        )

    def _checkout_sessions(self, db: Session, project_id: uuid.UUID) -> list[CheckoutSession]:
        return (
            db.query(CheckoutSession)
            .filter(CheckoutSession.project_id == project_id)
            .order_by(CheckoutSession.created_at.asc())
            .all()
        )
