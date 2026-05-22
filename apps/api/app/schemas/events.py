from uuid import UUID

from pydantic import BaseModel, Field


class EventCreateRequest(BaseModel):
    event_name: str
    project_id: UUID | None = None
    customer_id: UUID | None = None
    session_id: str | None = None
    properties: dict | None = None


class EventCreateResponse(BaseModel):
    event_id: UUID
    event_name: str
