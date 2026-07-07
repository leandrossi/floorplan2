from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import (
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
from app.db.session import get_engine, get_session_factory


def test_metadata_contains_foundational_tables() -> None:
    table_names = set(Base.metadata.tables.keys())
    assert table_names == {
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
    assert {
        "room_names_json",
        "alarm_panel_location_json",
        "alarm_panel_criteria_json",
    } <= set(Base.metadata.tables["reviews"].columns.keys())


def test_session_factory_from_test_database_url(monkeypatch) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://test:test@localhost:5432/floorplan_test",
    )
    get_engine.cache_clear()
    get_session_factory.cache_clear()

    from app.config import get_settings

    get_settings.cache_clear()

    engine = get_engine()
    factory = get_session_factory()
    session: Session = factory()
    try:
        assert engine.url.database == "floorplan_test"
        assert session.bind is engine
        assert User.__tablename__ in Base.metadata.tables
        assert Customer.__tablename__ in Base.metadata.tables
        assert Property.__tablename__ in Base.metadata.tables
        assert Project.__tablename__ in Base.metadata.tables
        assert Event.__tablename__ in Base.metadata.tables
        assert Review.__tablename__ in Base.metadata.tables
        assert Proposal.__tablename__ in Base.metadata.tables
        assert Product.__tablename__ in Base.metadata.tables
        assert PriceCatalogItem.__tablename__ in Base.metadata.tables
        assert KitPriceSnapshot.__tablename__ in Base.metadata.tables
        assert KitLineItem.__tablename__ in Base.metadata.tables
        assert CheckoutSession.__tablename__ in Base.metadata.tables
        assert Order.__tablename__ in Base.metadata.tables
        assert Email.__tablename__ in Base.metadata.tables
    finally:
        session.close()
