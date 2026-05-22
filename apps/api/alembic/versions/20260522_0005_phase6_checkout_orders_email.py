"""phase6 checkout orders email

Revision ID: 20260522_0005
Revises: 20260522_0004
Create Date: 2026-05-22

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260522_0005"
down_revision: Union[str, Sequence[str], None] = "20260522_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "checkout_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("property_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kit_price_snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_session_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("checkout_url", sa.Text(), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("provider_payment_reference", sa.String(length=128), nullable=True),
        sa.Column("last_provider_event_id", sa.String(length=128), nullable=True),
        sa.Column("provider_event_ids_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("raw_provider_metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["kit_price_snapshot_id"], ["kit_price_snapshots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["property_id"], ["properties.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_session_id"),
    )
    op.create_index("ix_checkout_sessions_project_id", "checkout_sessions", ["project_id"], unique=False)
    op.create_index("ix_checkout_sessions_customer_id", "checkout_sessions", ["customer_id"], unique=False)
    op.create_index("ix_checkout_sessions_property_id", "checkout_sessions", ["property_id"], unique=False)
    op.create_index(
        "ix_checkout_sessions_kit_price_snapshot_id",
        "checkout_sessions",
        ["kit_price_snapshot_id"],
        unique=False,
    )
    op.create_index("ix_checkout_sessions_provider", "checkout_sessions", ["provider"], unique=False)
    op.create_index("ix_checkout_sessions_status", "checkout_sessions", ["status"], unique=False)

    op.create_table(
        "orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_number", sa.String(length=32), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("property_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kit_price_snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("checkout_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payment_provider", sa.String(length=32), nullable=False),
        sa.Column("payment_provider_reference", sa.String(length=128), nullable=False),
        sa.Column("payment_status", sa.String(length=32), nullable=False),
        sa.Column("fulfillment_status", sa.String(length=32), nullable=False),
        sa.Column("total_cents", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["checkout_session_id"], ["checkout_sessions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["kit_price_snapshot_id"], ["kit_price_snapshots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["property_id"], ["properties.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["proposal_id"], ["proposals.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("checkout_session_id"),
        sa.UniqueConstraint("order_number"),
    )
    op.create_index("ix_orders_order_number", "orders", ["order_number"], unique=False)
    op.create_index("ix_orders_project_id", "orders", ["project_id"], unique=False)
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"], unique=False)
    op.create_index("ix_orders_property_id", "orders", ["property_id"], unique=False)
    op.create_index("ix_orders_proposal_id", "orders", ["proposal_id"], unique=False)
    op.create_index("ix_orders_kit_price_snapshot_id", "orders", ["kit_price_snapshot_id"], unique=False)
    op.create_index("ix_orders_checkout_session_id", "orders", ["checkout_session_id"], unique=False)
    op.create_index("ix_orders_payment_status", "orders", ["payment_status"], unique=False)
    op.create_index("ix_orders_fulfillment_status", "orders", ["fulfillment_status"], unique=False)

    op.create_table(
        "emails",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("recipient_email", sa.String(length=320), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_message_id", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_emails_project_id", "emails", ["project_id"], unique=False)
    op.create_index("ix_emails_order_id", "emails", ["order_id"], unique=False)
    op.create_index("ix_emails_customer_id", "emails", ["customer_id"], unique=False)
    op.create_index("ix_emails_kind", "emails", ["kind"], unique=False)
    op.create_index("ix_emails_status", "emails", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_emails_status", table_name="emails")
    op.drop_index("ix_emails_kind", table_name="emails")
    op.drop_index("ix_emails_customer_id", table_name="emails")
    op.drop_index("ix_emails_order_id", table_name="emails")
    op.drop_index("ix_emails_project_id", table_name="emails")
    op.drop_table("emails")
    op.drop_index("ix_orders_fulfillment_status", table_name="orders")
    op.drop_index("ix_orders_payment_status", table_name="orders")
    op.drop_index("ix_orders_checkout_session_id", table_name="orders")
    op.drop_index("ix_orders_kit_price_snapshot_id", table_name="orders")
    op.drop_index("ix_orders_proposal_id", table_name="orders")
    op.drop_index("ix_orders_property_id", table_name="orders")
    op.drop_index("ix_orders_customer_id", table_name="orders")
    op.drop_index("ix_orders_project_id", table_name="orders")
    op.drop_index("ix_orders_order_number", table_name="orders")
    op.drop_table("orders")
    op.drop_index("ix_checkout_sessions_status", table_name="checkout_sessions")
    op.drop_index("ix_checkout_sessions_provider", table_name="checkout_sessions")
    op.drop_index("ix_checkout_sessions_kit_price_snapshot_id", table_name="checkout_sessions")
    op.drop_index("ix_checkout_sessions_property_id", table_name="checkout_sessions")
    op.drop_index("ix_checkout_sessions_customer_id", table_name="checkout_sessions")
    op.drop_index("ix_checkout_sessions_project_id", table_name="checkout_sessions")
    op.drop_table("checkout_sessions")
