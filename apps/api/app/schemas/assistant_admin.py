from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AssistantPromptResponse(BaseModel):
    prompt_id: UUID
    version: int
    system_prompt: str
    fallback_idk_es: str
    fallback_idk_en: str
    fallback_no_price_es: str
    fallback_no_price_en: str
    fallback_out_of_scope_es: str
    fallback_out_of_scope_en: str
    is_active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class AssistantPromptUpdateRequest(BaseModel):
    system_prompt: str = Field(min_length=1)
    fallback_idk_es: str = Field(min_length=1)
    fallback_idk_en: str = Field(min_length=1)
    fallback_no_price_es: str = Field(min_length=1)
    fallback_no_price_en: str = Field(min_length=1)
    fallback_out_of_scope_es: str = Field(min_length=1)
    fallback_out_of_scope_en: str = Field(min_length=1)


class AssistantFaqEntryResponse(BaseModel):
    entry_id: UUID
    entry_key: str
    step: str
    scope: str
    needs_project: str | None = None
    q_es: str
    q_en: str
    a_es: str
    a_en: str
    enabled: bool
    sort_order: int
    updated_by: str
    created_at: datetime
    updated_at: datetime


class AssistantFaqEntryCreateRequest(BaseModel):
    entry_key: str = Field(min_length=1, max_length=32)
    step: str = Field(min_length=1, max_length=64)
    scope: str = Field(min_length=1, max_length=64)
    needs_project: str | None = Field(default=None, max_length=64)
    q_es: str = Field(min_length=1)
    q_en: str = Field(min_length=1)
    a_es: str = Field(min_length=1)
    a_en: str = Field(min_length=1)
    enabled: bool = True
    sort_order: int = 0


class AssistantFaqEntryUpdateRequest(BaseModel):
    step: str | None = Field(default=None, max_length=64)
    scope: str | None = Field(default=None, max_length=64)
    needs_project: str | None = Field(default=None, max_length=64)
    q_es: str | None = None
    q_en: str | None = None
    a_es: str | None = None
    a_en: str | None = None
    enabled: bool | None = None
    sort_order: int | None = None


class AssistantConfigResponse(BaseModel):
    prompt: AssistantPromptResponse
    entries: list[AssistantFaqEntryResponse] = Field(default_factory=list)
