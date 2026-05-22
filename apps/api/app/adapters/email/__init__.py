from app.adapters.email.base import EmailAdapter, EmailMessage, EmailSendResult
from app.adapters.email.logging import LoggingEmailAdapter

__all__ = [
    "EmailAdapter",
    "EmailMessage",
    "EmailSendResult",
    "LoggingEmailAdapter",
]
