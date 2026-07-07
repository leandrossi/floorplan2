"""procedural catalog exact-match columns

Revision ID: 20260630_0010
Revises: 20260629_0009
Create Date: 2026-06-30

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260630_0010"
down_revision: Union[str, Sequence[str], None] = "20260629_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("floorplan_templates", sa.Column("dormitorios", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("floorplan_templates", sa.Column("banos", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("floorplan_templates", sa.Column("cocina", sa.Integer(), nullable=False, server_default="0"))
    op.add_column(
        "floorplan_templates",
        sa.Column("living_comedor", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column("floorplan_templates", sa.Column("lavadero", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("floorplan_templates", sa.Column("cochera", sa.Integer(), nullable=False, server_default="0"))
    op.add_column(
        "floorplan_templates",
        sa.Column("oficina_escritorio", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("floorplan_templates", sa.Column("otros", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("floorplan_templates", sa.Column("variant_index", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("floorplan_templates", sa.Column("generator_version", sa.String(length=64), nullable=True))
    op.add_column("floorplan_templates", sa.Column("generation_seed", sa.Integer(), nullable=True))
    op.add_column("floorplan_templates", sa.Column("matrix_checksum", sa.String(length=80), nullable=True))
    op.add_column(
        "floorplan_templates",
        sa.Column("validation_status", sa.String(length=32), nullable=False, server_default="unknown"),
    )
    op.add_column(
        "floorplan_templates",
        sa.Column("rooms_metadata_json", sa.dialects.postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    op.create_index(
        "ix_floorplan_templates_exact_active",
        "floorplan_templates",
        [
            "dormitorios",
            "banos",
            "cocina",
            "living_comedor",
            "lavadero",
            "cochera",
            "oficina_escritorio",
            "otros",
            "is_active",
            "variant_index",
        ],
        unique=False,
    )
    op.create_index(
        "uq_floorplan_templates_generator_variant",
        "floorplan_templates",
        [
            "generator_version",
            "dormitorios",
            "banos",
            "cocina",
            "living_comedor",
            "lavadero",
            "cochera",
            "oficina_escritorio",
            "otros",
            "variant_index",
        ],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_floorplan_templates_generator_variant", table_name="floorplan_templates")
    op.drop_index("ix_floorplan_templates_exact_active", table_name="floorplan_templates")
    op.drop_column("floorplan_templates", "rooms_metadata_json")
    op.drop_column("floorplan_templates", "validation_status")
    op.drop_column("floorplan_templates", "matrix_checksum")
    op.drop_column("floorplan_templates", "generation_seed")
    op.drop_column("floorplan_templates", "generator_version")
    op.drop_column("floorplan_templates", "variant_index")
    op.drop_column("floorplan_templates", "otros")
    op.drop_column("floorplan_templates", "oficina_escritorio")
    op.drop_column("floorplan_templates", "cochera")
    op.drop_column("floorplan_templates", "lavadero")
    op.drop_column("floorplan_templates", "living_comedor")
    op.drop_column("floorplan_templates", "cocina")
    op.drop_column("floorplan_templates", "banos")
    op.drop_column("floorplan_templates", "dormitorios")
