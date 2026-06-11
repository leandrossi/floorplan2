"""order price revision columns

Revision ID: 20260610_0007
Revises: 20260608_0006
Create Date: 2026-06-10

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260610_0007"
down_revision: Union[str, Sequence[str], None] = "20260608_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("active_kit_price_snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("active_proposal_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("price_revision_status", sa.String(length=32), nullable=False, server_default="original"),
    )
    op.add_column("orders", sa.Column("revised_total_cents", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("revised_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("revised_by", sa.String(length=255), nullable=True))
    op.create_foreign_key(
        "fk_orders_active_kit_price_snapshot_id",
        "orders",
        "kit_price_snapshots",
        ["active_kit_price_snapshot_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_orders_active_proposal_id",
        "orders",
        "proposals",
        ["active_proposal_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_orders_active_kit_price_snapshot_id",
        "orders",
        ["active_kit_price_snapshot_id"],
        unique=False,
    )
    op.create_index("ix_orders_active_proposal_id", "orders", ["active_proposal_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_orders_active_proposal_id", table_name="orders")
    op.drop_index("ix_orders_active_kit_price_snapshot_id", table_name="orders")
    op.drop_constraint("fk_orders_active_proposal_id", "orders", type_="foreignkey")
    op.drop_constraint("fk_orders_active_kit_price_snapshot_id", "orders", type_="foreignkey")
    op.drop_column("orders", "revised_by")
    op.drop_column("orders", "revised_at")
    op.drop_column("orders", "revised_total_cents")
    op.drop_column("orders", "price_revision_status")
    op.drop_column("orders", "active_proposal_id")
    op.drop_column("orders", "active_kit_price_snapshot_id")
