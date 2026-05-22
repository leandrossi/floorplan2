from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models.catalog import PriceCatalogItem, Product
from app.db.models.pricing import KitLineItem, KitPriceSnapshot
from app.db.models.proposal import Proposal
from app.schemas.pricing import KitLineItemResponse, KitPriceSnapshotResponse
from app.services.event_service import EventService
from app.services.proposal_service import PROPOSAL_LABELS
from app.services.project_service import ProjectService


class PricingError(Exception):
    pass


class PriceSnapshotNotFoundError(Exception):
    pass


class PricingService:
    def __init__(
        self,
        project_service: ProjectService | None = None,
        event_service: EventService | None = None,
    ) -> None:
        self._projects = project_service or ProjectService()
        self._events = event_service

    def create_snapshot(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        proposal_id: uuid.UUID,
        currency: str | None = None,
    ) -> KitPriceSnapshotResponse:
        project = self._projects.get(db, project_id)
        currency_code = (currency or get_settings().default_currency).upper()
        self._record_event(db, "kit_price_requested", project_id=project_id, proposal_id=proposal_id, currency=currency_code)

        proposal = db.get(Proposal, proposal_id)
        try:
            if proposal is None or proposal.project_id != project_id:
                raise PricingError("Proposal not found for project.")
            if proposal.status != "ready":
                raise PricingError("Only ready proposals can be priced.")
            if project.selected_proposal_id != proposal.id:
                raise PricingError("Proposal must be selected before pricing.")

            line_inputs = self._build_line_inputs(db, proposal, currency_code)
            now = datetime.now(timezone.utc)
            subtotal = sum(item["subtotal_cents"] for item in line_inputs)
            tax = 0
            discount = 0
            total = subtotal + tax - discount
            snapshot = KitPriceSnapshot(
                project_id=project_id,
                proposal_id=proposal.id,
                status="draft",
                currency=currency_code,
                subtotal_cents=subtotal,
                tax_cents=tax,
                discount_cents=discount,
                total_cents=total,
                expires_at=now + timedelta(hours=get_settings().kit_price_snapshot_ttl_hours),
            )
            db.add(snapshot)
            db.flush()

            for item in line_inputs:
                db.add(KitLineItem(kit_price_snapshot_id=snapshot.id, **item))

            project.status = "priced"
            project.current_step = "pricing"
            self._record_event(
                db,
                "kit_price_created",
                project_id=project_id,
                proposal_id=proposal.id,
                kit_price_snapshot_id=snapshot.id,
                total_cents=total,
                currency=currency_code,
            )
            db.flush()
            return self.get_snapshot(db, snapshot.id)
        except PricingError as exc:
            self._record_event(
                db,
                "kit_price_failed",
                project_id=project_id,
                proposal_id=proposal_id,
                reason=str(exc),
            )
            db.flush()
            raise

    def get_snapshot(self, db: Session, snapshot_id: uuid.UUID) -> KitPriceSnapshotResponse:
        snapshot = db.get(KitPriceSnapshot, snapshot_id)
        if snapshot is None:
            raise PriceSnapshotNotFoundError(str(snapshot_id))

        proposal = db.get(Proposal, snapshot.proposal_id)
        if proposal is None:
            raise PriceSnapshotNotFoundError("Snapshot proposal not found.")

        if self._is_expired(snapshot):
            snapshot.status = "expired"
            self._record_event(
                db,
                "kit_price_expired",
                project_id=snapshot.project_id,
                kit_price_snapshot_id=snapshot.id,
            )
            db.flush()

        self._record_event(
            db,
            "kit_price_viewed",
            project_id=snapshot.project_id,
            kit_price_snapshot_id=snapshot.id,
        )
        rows = (
            db.query(KitLineItem)
            .filter(KitLineItem.kit_price_snapshot_id == snapshot.id)
            .order_by(KitLineItem.created_at.asc())
            .all()
        )
        checkout_available = snapshot.status == "draft" and not self._is_expired(snapshot)
        return KitPriceSnapshotResponse(
            kit_price_snapshot_id=snapshot.id,
            project_id=snapshot.project_id,
            proposal_id=snapshot.proposal_id,
            status=snapshot.status,
            selected_security_level=proposal.security_level,
            package_label=PROPOSAL_LABELS[proposal.security_level],
            line_items=[
                KitLineItemResponse(
                    sku=row.sku,
                    name=row.name,
                    device_type=row.device_type,
                    purpose=row.purpose,
                    quantity=row.quantity,
                    unit_price_cents=row.unit_price_cents,
                    subtotal_cents=row.subtotal_cents,
                )
                for row in rows
            ],
            subtotal_cents=snapshot.subtotal_cents,
            tax_cents=snapshot.tax_cents,
            discount_cents=snapshot.discount_cents,
            total_cents=snapshot.total_cents,
            currency=snapshot.currency,
            expires_at=snapshot.expires_at,
            checkout_available=checkout_available,
            blocking_reason=None if checkout_available else self._blocking_reason(snapshot),
        )

    def _build_line_inputs(
        self,
        db: Session,
        proposal: Proposal,
        currency: str,
    ) -> list[dict]:
        device_counts = proposal.device_counts_json or {}
        if not device_counts:
            raise PricingError("Proposal has no device counts to price.")

        rows = []
        for device_type, quantity in sorted(device_counts.items()):
            if quantity <= 0:
                continue
            product = self._active_product_for_device_type(db, device_type)
            price = self._active_price_for_product(db, product.id, currency)
            rows.append(
                {
                    "product_id": product.id,
                    "sku": product.sku,
                    "name": product.name,
                    "device_type": product.device_type,
                    "purpose": self._purpose_for_device_type(product.device_type),
                    "quantity": quantity,
                    "unit_price_cents": price.unit_price_cents,
                    "subtotal_cents": quantity * price.unit_price_cents,
                }
            )
        if not rows:
            raise PricingError("Proposal has no positive device quantities to price.")
        return rows

    def _active_product_for_device_type(self, db: Session, device_type: str) -> Product:
        rows = (
            db.query(Product)
            .filter(Product.device_type == device_type, Product.active.is_(True))
            .order_by(Product.created_at.asc())
            .all()
        )
        if not rows:
            raise PricingError(f"No active product maps planner device type '{device_type}'.")
        if len(rows) > 1:
            raise PricingError(f"Multiple active products map planner device type '{device_type}'.")
        return rows[0]

    def _active_price_for_product(
        self,
        db: Session,
        product_id: uuid.UUID,
        currency: str,
    ) -> PriceCatalogItem:
        now = datetime.now(timezone.utc)
        rows = (
            db.query(PriceCatalogItem)
            .filter(
                PriceCatalogItem.product_id == product_id,
                PriceCatalogItem.currency == currency,
                PriceCatalogItem.active.is_(True),
                PriceCatalogItem.effective_from <= now,
            )
            .all()
        )
        rows = [row for row in rows if row.effective_to is None or row.effective_to > now]
        if not rows:
            raise PricingError(f"No active {currency} price exists for product.")
        if len(rows) > 1:
            raise PricingError("Multiple active prices match product and currency.")
        return rows[0]

    def _is_expired(self, snapshot: KitPriceSnapshot) -> bool:
        expires_at = snapshot.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return expires_at <= datetime.now(timezone.utc)

    def _blocking_reason(self, snapshot: KitPriceSnapshot) -> str | None:
        if snapshot.status == "expired" or self._is_expired(snapshot):
            return "Price snapshot expired."
        if snapshot.status != "draft":
            return f"Snapshot status is {snapshot.status}."
        return None

    def _purpose_for_device_type(self, device_type: str) -> str:
        return {
            "panel": "Alarm control hub",
            "keyboard": "Alarm keypad control",
            "magnetic": "Door or window opening detection",
            "pir": "Motion detection",
            "pircam": "Motion detection with image verification",
            "siren_indoor": "Indoor audible alarm",
            "siren_outdoor": "Outdoor audible alarm",
        }.get(device_type, "Security device")

    def _record_event(self, db: Session, event_name: str, *, project_id: uuid.UUID, **properties) -> None:
        if self._events is None:
            return
        self._events.record(
            db,
            event_name=event_name,
            project_id=project_id,
            properties={key: str(value) for key, value in properties.items()},
        )
