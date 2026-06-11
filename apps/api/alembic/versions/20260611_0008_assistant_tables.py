"""assistant prompt and faq tables

Revision ID: 20260611_0008
Revises: 20260610_0007
Create Date: 2026-06-11

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260611_0008"
down_revision: Union[str, Sequence[str], None] = "20260610_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "assistant_prompts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("fallback_idk_es", sa.Text(), nullable=False),
        sa.Column("fallback_idk_en", sa.Text(), nullable=False),
        sa.Column("fallback_no_price_es", sa.Text(), nullable=False),
        sa.Column("fallback_no_price_en", sa.Text(), nullable=False),
        sa.Column("fallback_out_of_scope_es", sa.Text(), nullable=False),
        sa.Column("fallback_out_of_scope_en", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assistant_prompts_is_active", "assistant_prompts", ["is_active"], unique=False)

    op.create_table(
        "assistant_faq_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entry_key", sa.String(length=32), nullable=False),
        sa.Column("step", sa.String(length=64), nullable=False),
        sa.Column("scope", sa.String(length=64), nullable=False),
        sa.Column("needs_project", sa.String(length=64), nullable=True),
        sa.Column("q_es", sa.Text(), nullable=False),
        sa.Column("q_en", sa.Text(), nullable=False),
        sa.Column("a_es", sa.Text(), nullable=False),
        sa.Column("a_en", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("updated_by", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entry_key"),
    )
    op.create_index("ix_assistant_faq_entries_step", "assistant_faq_entries", ["step"], unique=False)
    op.create_index("ix_assistant_faq_entries_enabled", "assistant_faq_entries", ["enabled"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_assistant_faq_entries_enabled", table_name="assistant_faq_entries")
    op.drop_index("ix_assistant_faq_entries_step", table_name="assistant_faq_entries")
    op.drop_table("assistant_faq_entries")
    op.drop_index("ix_assistant_prompts_is_active", table_name="assistant_prompts")
    op.drop_table("assistant_prompts")
