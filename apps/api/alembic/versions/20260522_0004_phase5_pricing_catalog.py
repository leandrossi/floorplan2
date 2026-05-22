"""phase5 pricing catalog

Revision ID: 20260522_0004
Revises: 20260522_0003
Create Date: 2026-05-22

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260522_0004"
down_revision: Union[str, Sequence[str], None] = "20260522_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=False),
        sa.Column("device_type", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sku"),
    )
    op.create_index("ix_products_device_type", "products", ["device_type"], unique=False)
    op.create_index("ix_products_active", "products", ["active"], unique=False)

    op.create_table(
        "price_catalog_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("unit_price_cents", sa.Integer(), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_price_catalog_items_product_id", "price_catalog_items", ["product_id"], unique=False)
    op.create_index("ix_price_catalog_items_active", "price_catalog_items", ["active"], unique=False)
    op.create_index("ix_price_catalog_items_effective_from", "price_catalog_items", ["effective_from"], unique=False)

    op.create_table(
        "kit_price_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("subtotal_cents", sa.Integer(), nullable=False),
        sa.Column("tax_cents", sa.Integer(), nullable=False),
        sa.Column("discount_cents", sa.Integer(), nullable=False),
        sa.Column("total_cents", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_kit_price_snapshots_project_id", "kit_price_snapshots", ["project_id"], unique=False)
    op.create_index("ix_kit_price_snapshots_proposal_id", "kit_price_snapshots", ["proposal_id"], unique=False)
    op.create_index("ix_kit_price_snapshots_status", "kit_price_snapshots", ["status"], unique=False)

    op.create_table(
        "kit_line_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kit_price_snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("device_type", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=255), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price_cents", sa.Integer(), nullable=False),
        sa.Column("subtotal_cents", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["kit_price_snapshot_id"], ["kit_price_snapshots.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_kit_line_items_kit_price_snapshot_id", "kit_line_items", ["kit_price_snapshot_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_kit_line_items_kit_price_snapshot_id", table_name="kit_line_items")
    op.drop_table("kit_line_items")
    op.drop_index("ix_kit_price_snapshots_status", table_name="kit_price_snapshots")
    op.drop_index("ix_kit_price_snapshots_proposal_id", table_name="kit_price_snapshots")
    op.drop_index("ix_kit_price_snapshots_project_id", table_name="kit_price_snapshots")
    op.drop_table("kit_price_snapshots")
    op.drop_index("ix_price_catalog_items_effective_from", table_name="price_catalog_items")
    op.drop_index("ix_price_catalog_items_active", table_name="price_catalog_items")
    op.drop_index("ix_price_catalog_items_product_id", table_name="price_catalog_items")
    op.drop_table("price_catalog_items")
    op.drop_index("ix_products_active", table_name="products")
    op.drop_index("ix_products_device_type", table_name="products")
    op.drop_table("products")
