from __future__ import annotations

from pydantic import BaseModel, Field


class AssistantChatMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=4000)


class AssistantChatRequest(BaseModel):
    messages: list[AssistantChatMessage] = Field(min_length=1, max_length=40)
    step_id: str = Field(min_length=1, max_length=64)
    lang: str = Field(default="en", pattern="^(es|en)$")


class AssistantChatResponse(BaseModel):
    answer: str
    can_answer: bool
    used_fallback: bool
