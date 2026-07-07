from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from app.db.base import Base
from app.db.models import (  # noqa: F401
    AssistantFaqEntry,
    AssistantPrompt,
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
        "floorplan_templates",
        "project_floors",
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
        "assistant_prompts",
        "assistant_faq_entries",
    }

    api_root = Path(__file__).resolve().parents[1]
    config = Config(str(api_root / "alembic.ini"))
    config.set_main_option("script_location", str(api_root / "alembic"))
    script = ScriptDirectory.from_config(config)
    head = script.get_current_head()
    assert head == "20260629_0009"
