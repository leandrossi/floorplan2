from __future__ import annotations

import smtplib
import uuid
from email.message import EmailMessage as SmtpEmailMessage

from app.adapters.email.base import EmailMessage, EmailSendResult


class SmtpEmailAdapter:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        from_address: str,
        reply_to: str | None = None,
        use_tls: bool = True,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._from_address = from_address
        self._reply_to = reply_to
        self._use_tls = use_tls

    def get_provider_name(self) -> str:
        return "smtp"

    def send_email(self, message: EmailMessage) -> EmailSendResult:
        smtp_message = SmtpEmailMessage()
        smtp_message["From"] = self._from_address
        smtp_message["To"] = message.to
        smtp_message["Subject"] = message.subject
        if message.reply_to or self._reply_to:
            smtp_message["Reply-To"] = message.reply_to or self._reply_to
        smtp_message.set_content(self._render_text(message))

        provider_message_id = f"smtp_{uuid.uuid4().hex}"
        try:
            with smtplib.SMTP(self._host, self._port, timeout=20) as client:
                if self._use_tls:
                    client.starttls()
                client.login(self._username, self._password)
                client.send_message(smtp_message)
        except Exception as exc:  # noqa: BLE001 - email failure must be persisted for admin visibility.
            return EmailSendResult(
                provider=self.get_provider_name(),
                provider_message_id=None,
                status="failed",
                error_message=str(exc),
            )

        return EmailSendResult(
            provider=self.get_provider_name(),
            provider_message_id=provider_message_id,
            status="sent",
        )

    def _render_text(self, message: EmailMessage) -> str:
        lines = [
            "Your security kit order is confirmed.",
            "",
            f"Template: {message.template_key}",
        ]
        for key, value in sorted(message.template_data.items()):
            lines.append(f"{key}: {value}")
        return "\n".join(lines)
