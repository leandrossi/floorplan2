from app.adapters.email.base import EmailAdapter, EmailMessage, EmailSendResult
from app.adapters.email.logging import LoggingEmailAdapter
from app.adapters.email.smtp import SmtpEmailAdapter

__all__ = [
    "EmailAdapter",
    "EmailMessage",
    "EmailSendResult",
    "LoggingEmailAdapter",
    "SmtpEmailAdapter",
]
