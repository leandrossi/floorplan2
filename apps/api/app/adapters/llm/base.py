from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LlmMessage:
    role: str
    content: str


@dataclass(frozen=True)
class LlmCompletion:
    content: str
    can_answer: bool


class LlmAdapter:
    def complete(
        self,
        *,
        system_prompt: str,
        messages: list[LlmMessage],
        model: str,
        temperature: float = 0.0,
    ) -> LlmCompletion:
        raise NotImplementedError
