import uuid

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, uuid_pk


class AssistantPrompt(Base, TimestampMixin):
    __tablename__ = "assistant_prompts"

    id: Mapped[uuid.UUID] = uuid_pk()
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    fallback_idk_es: Mapped[str] = mapped_column(Text, nullable=False)
    fallback_idk_en: Mapped[str] = mapped_column(Text, nullable=False)
    fallback_no_price_es: Mapped[str] = mapped_column(Text, nullable=False)
    fallback_no_price_en: Mapped[str] = mapped_column(Text, nullable=False)
    fallback_out_of_scope_es: Mapped[str] = mapped_column(Text, nullable=False)
    fallback_out_of_scope_en: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False, default="system")


class AssistantFaqEntry(Base, TimestampMixin):
    __tablename__ = "assistant_faq_entries"

    id: Mapped[uuid.UUID] = uuid_pk()
    entry_key: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    step: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(String(64), nullable=False)
    needs_project: Mapped[str | None] = mapped_column(String(64), nullable=True)
    q_es: Mapped[str] = mapped_column(Text, nullable=False)
    q_en: Mapped[str] = mapped_column(Text, nullable=False)
    a_es: Mapped[str] = mapped_column(Text, nullable=False)
    a_en: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_by: Mapped[str] = mapped_column(String(255), nullable=False, default="system")
