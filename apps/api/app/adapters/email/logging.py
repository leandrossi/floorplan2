from __future__ import annotations

import hashlib
import logging

from app.adapters.email.base import EmailMessage, EmailSendResult

logger = logging.getLogger(__name__)


class LoggingEmailAdapter:
    def __init__(self, *, fail_sends: bool = False) -> None:
        self._fail_sends = fail_sends

    def get_provider_name(self) -> str:
        return "logging"

    def send_email(self, message: EmailMessage) -> EmailSendResult:
        logger.info("Logging email adapter send: template=%s to=%s", message.template_key, message.to)
        if self._fail_sends:
            return EmailSendResult(
                provider=self.get_provider_name(),
                provider_message_id=None,
                status="failed",
                error_message="Logging email adapter configured to fail.",
            )

        digest = hashlib.sha256(
            f"{message.to}:{message.subject}:{message.template_key}".encode("utf-8")
        ).hexdigest()[:16]
        return EmailSendResult(
            provider=self.get_provider_name(),
            provider_message_id=f"log_{digest}",
            status="sent",
        )
