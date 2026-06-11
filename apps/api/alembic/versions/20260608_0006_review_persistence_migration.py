"""review persistence migration

Revision ID: 20260608_0006
Revises: 20260522_0005
Create Date: 2026-06-08

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260608_0006"
down_revision: Union[str, Sequence[str], None] = "20260522_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "reviews",
        sa.Column("room_names_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "reviews",
        sa.Column("alarm_panel_location_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "reviews",
        sa.Column("alarm_panel_criteria_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("reviews", "alarm_panel_criteria_json")
    op.drop_column("reviews", "alarm_panel_location_json")
    op.drop_column("reviews", "room_names_json")
