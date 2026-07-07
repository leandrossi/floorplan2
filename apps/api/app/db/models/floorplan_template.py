import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, uuid_pk

ENVIRONMENT_COUNT_KEYS = (
    "dormitorios",
    "banos",
    "cocina",
    "living_comedor",
    "lavadero",
    "cochera",
    "oficina_escritorio",
    "otros",
)


class FloorplanTemplate(Base):
    __tablename__ = "floorplan_templates"
    __table_args__ = (UniqueConstraint("template_id", "version", name="uq_floorplan_templates_id_version"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    template_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    environment_counts_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"), nullable=False
    )
    cell_size_m: Mapped[float] = mapped_column(Float, nullable=False)
    grid_shape_json: Mapped[list[int]] = mapped_column(JSON().with_variant(JSONB, "postgresql"), nullable=False)
    struct_json: Mapped[list[list[int]]] = mapped_column(JSON().with_variant(JSONB, "postgresql"), nullable=False)
    rooms_json: Mapped[list[list[int]]] = mapped_column(JSON().with_variant(JSONB, "postgresql"), nullable=False)
    rooms_inferred_json: Mapped[list[list[int]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"), nullable=False
    )
    preview_asset_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    dormitorios: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    banos: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cocina: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    living_comedor: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    lavadero: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cochera: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    oficina_escritorio: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    otros: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    variant_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    generator_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    generation_seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    matrix_checksum: Mapped[str | None] = mapped_column(String(80), nullable=True)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    rooms_metadata_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"), nullable=True
    )
    source_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    license_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
