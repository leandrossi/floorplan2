from alembic.config import Config
from alembic.script import ScriptDirectory

from app.db.base import Base
from app.db.models import Customer, Event, Property, Project, Proposal, Review, User  # noqa: F401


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
    }

    config = Config("alembic.ini")
    script = ScriptDirectory.from_config(config)
    head = script.get_current_head()
    assert head == "20260522_0003"
