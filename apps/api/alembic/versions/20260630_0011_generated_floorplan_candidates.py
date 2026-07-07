"""generated floorplan candidates

Revision ID: 20260630_0011
Revises: 20260630_0010
Create Date: 2026-06-30

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260630_0011"
down_revision: Union[str, Sequence[str], None] = "20260630_0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "generated_floorplan_candidates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_floor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("generation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("storage_uri", sa.Text(), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("generation_params_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("candidate_index", sa.Integer(), nullable=False),
        sa.Column("selected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_floor_id"], ["project_floors.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_generated_floorplan_candidates_project_id",
        "generated_floorplan_candidates",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        "ix_generated_floorplan_candidates_project_floor_id",
        "generated_floorplan_candidates",
        ["project_floor_id"],
        unique=False,
    )
    op.create_index(
        "ix_generated_floorplan_candidates_generation_id",
        "generated_floorplan_candidates",
        ["generation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_generated_floorplan_candidates_generation_id", table_name="generated_floorplan_candidates")
    op.drop_index("ix_generated_floorplan_candidates_project_floor_id", table_name="generated_floorplan_candidates")
    op.drop_index("ix_generated_floorplan_candidates_project_id", table_name="generated_floorplan_candidates")
    op.drop_table("generated_floorplan_candidates")
