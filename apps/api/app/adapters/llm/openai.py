from __future__ import annotations

import json
from typing import Any

import httpx

from app.adapters.llm.base import LlmAdapter, LlmCompletion, LlmMessage


class OpenAiLlmAdapter(LlmAdapter):
    def __init__(self, api_key: str, *, timeout_seconds: float = 30.0) -> None:
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    def complete(
        self,
        *,
        system_prompt: str,
        messages: list[LlmMessage],
        model: str,
        temperature: float = 0.0,
    ) -> LlmCompletion:
        payload = {
            "model": model,
            "temperature": temperature,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "assistant_reply",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "can_answer": {"type": "boolean"},
                            "answer": {"type": "string"},
                        },
                        "required": ["can_answer", "answer"],
                        "additionalProperties": False,
                    },
                },
            },
            "messages": [
                {"role": "system", "content": system_prompt},
                *[{"role": message.role, "content": message.content} for message in messages],
            ],
        }
        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self._timeout_seconds,
        )
        response.raise_for_status()
        body = response.json()
        content = self._message_content(body)
        parsed = json.loads(content)
        return LlmCompletion(
            content=str(parsed.get("answer", "")).strip(),
            can_answer=bool(parsed.get("can_answer", False)),
        )

    @staticmethod
    def _message_content(body: dict[str, Any]) -> str:
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError("OpenAI response missing choices.")
        message = choices[0].get("message", {})
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("OpenAI response missing message content.")
        return content
