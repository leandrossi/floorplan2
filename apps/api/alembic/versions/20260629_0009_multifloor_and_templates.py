"""multifloor and floorplan template catalog

Revision ID: 20260629_0009
Revises: 20260611_0008
Create Date: 2026-06-29

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260629_0009"
down_revision: Union[str, Sequence[str], None] = "20260611_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "project_floors",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("floor_index", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("is_main_floor", sa.Boolean(), nullable=False),
        sa.Column("template_id", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "floor_index", name="uq_project_floors_project_index"),
    )
    op.create_index("ix_project_floors_project_id", "project_floors", ["project_id"], unique=False)

    op.create_table(
        "floorplan_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("template_id", sa.String(length=128), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=255), nullable=False),
        sa.Column("environment_counts_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cell_size_m", sa.Float(), nullable=False),
        sa.Column("grid_shape_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("struct_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rooms_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rooms_inferred_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("preview_asset_path", sa.Text(), nullable=True),
        sa.Column("source_name", sa.String(length=128), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("license_notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_id", "version", name="uq_floorplan_templates_id_version"),
    )
    op.create_index("ix_floorplan_templates_template_id", "floorplan_templates", ["template_id"], unique=False)

    op.add_column("projects", sa.Column("global_source_type", sa.String(length=32), nullable=True))
    op.add_column("projects", sa.Column("main_floor_index", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("projects", sa.Column("floors_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")))

    for table in ("floorplan_uploads", "planner_runs", "reviews", "artifacts"):
        op.add_column(table, sa.Column("project_floor_id", postgresql.UUID(as_uuid=True), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_project_floor_id",
            table,
            "project_floors",
            ["project_floor_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.create_index(f"ix_{table}_project_floor_id", table, ["project_floor_id"], unique=False)


def downgrade() -> None:
    for table in ("artifacts", "reviews", "planner_runs", "floorplan_uploads"):
        op.drop_index(f"ix_{table}_project_floor_id", table_name=table)
        op.drop_constraint(f"fk_{table}_project_floor_id", table, type_="foreignkey")
        op.drop_column(table, "project_floor_id")

    op.drop_column("projects", "floors_locked")
    op.drop_column("projects", "main_floor_index")
    op.drop_column("projects", "global_source_type")

    op.drop_index("ix_floorplan_templates_template_id", table_name="floorplan_templates")
    op.drop_table("floorplan_templates")

    op.drop_index("ix_project_floors_project_id", table_name="project_floors")
    op.drop_table("project_floors")
