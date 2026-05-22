from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    template_key: str
    template_data: dict[str, Any]
    reply_to: str | None = None


@dataclass(frozen=True)
class EmailSendResult:
    provider: str
    provider_message_id: str | None
    status: str
    error_message: str | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class EmailAdapter(Protocol):
    def get_provider_name(self) -> str:
        raise NotImplementedError

    def send_email(self, message: EmailMessage) -> EmailSendResult:
        raise NotImplementedError
