from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.events import Event


class EventService:
    def record(
        self,
        db: Session,
        *,
        event_name: str,
        project_id: uuid.UUID | None = None,
        customer_id: uuid.UUID | None = None,
        session_id: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> Event:
        row = Event(
            project_id=project_id,
            customer_id=customer_id,
            session_id=session_id,
            event_name=event_name,
            properties_json=properties,
        )
        db.add(row)
        db.flush()
        return row
