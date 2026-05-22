from alembic.config import Config
from alembic.script import ScriptDirectory

from app.db.base import Base
from app.db.models import (  # noqa: F401
    CheckoutSession,
    Customer,
    Email,
    Event,
    KitLineItem,
    KitPriceSnapshot,
    Order,
    PriceCatalogItem,
    Product,
    Property,
    Project,
    Proposal,
    Review,
    User,
)


def test_alembic_metadata_and_revision_chain() -> None:
    assert set(Base.metadata.tables.keys()) == {
        "users",
        "customers",
        "properties",
        "projects",
        "events",
        "floorplan_uploads",
        "planner_runs",
        "artifacts",
        "reviews",
        "proposals",
        "products",
        "price_catalog_items",
        "kit_price_snapshots",
        "kit_line_items",
        "checkout_sessions",
        "orders",
        "emails",
    }

    config = Config("alembic.ini")
    script = ScriptDirectory.from_config(config)
    head = script.get_current_head()
    assert head == "20260522_0005"
