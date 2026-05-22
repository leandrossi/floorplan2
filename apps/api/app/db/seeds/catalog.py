from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models.catalog import PriceCatalogItem, Product

PRODUCT_SEED_DATA = [
    {
        "sku": "DEV-PANEL-001",
        "device_type": "panel",
        "name": "Demo Alarm Panel",
        "description": "Development placeholder panel product. Replace before production launch.",
        "category": "control",
        "unit_price_cents": 19900,
    },
    {
        "sku": "DEV-KEYBOARD-001",
        "device_type": "keyboard",
        "name": "Demo Keypad",
        "description": "Development placeholder keypad product. Replace before production launch.",
        "category": "control",
        "unit_price_cents": 8900,
    },
    {
        "sku": "DEV-MAGNETIC-001",
        "device_type": "magnetic",
        "name": "Demo Magnetic Contact",
        "description": "Development placeholder magnetic contact. Replace before production launch.",
        "category": "sensor",
        "unit_price_cents": 2900,
    },
    {
        "sku": "DEV-PIR-001",
        "device_type": "pir",
        "name": "Demo Motion Sensor",
        "description": "Development placeholder PIR sensor. Replace before production launch.",
        "category": "sensor",
        "unit_price_cents": 4900,
    },
    {
        "sku": "DEV-PIRCAM-001",
        "device_type": "pircam",
        "name": "Demo Camera Motion Sensor",
        "description": "Development placeholder PIR camera. Replace before production launch.",
        "category": "sensor",
        "unit_price_cents": 9900,
    },
    {
        "sku": "DEV-SIREN-IN-001",
        "device_type": "siren_indoor",
        "name": "Demo Indoor Siren",
        "description": "Development placeholder indoor siren. Replace before production launch.",
        "category": "siren",
        "unit_price_cents": 5900,
    },
    {
        "sku": "DEV-SIREN-OUT-001",
        "device_type": "siren_outdoor",
        "name": "Demo Outdoor Siren",
        "description": "Development placeholder outdoor siren. Replace before production launch.",
        "category": "siren",
        "unit_price_cents": 7900,
    },
]


def seed_catalog(db: Session, *, currency: str = "EUR", effective_from: datetime | None = None) -> None:
    effective = effective_from or datetime(2026, 1, 1, tzinfo=timezone.utc)
    for row in PRODUCT_SEED_DATA:
        product = db.query(Product).filter(Product.sku == row["sku"]).first()
        if product is None:
            product = Product(
                sku=row["sku"],
                device_type=row["device_type"],
                name=row["name"],
                description=row["description"],
                category=row["category"],
                active=True,
            )
            db.add(product)
            db.flush()

        active_price = (
            db.query(PriceCatalogItem)
            .filter(
                PriceCatalogItem.product_id == product.id,
                PriceCatalogItem.currency == currency,
                PriceCatalogItem.active.is_(True),
            )
            .first()
        )
        if active_price is None:
            db.add(
                PriceCatalogItem(
                    product_id=product.id,
                    currency=currency,
                    unit_price_cents=row["unit_price_cents"],
                    effective_from=effective,
                    active=True,
                )
            )
    db.flush()
