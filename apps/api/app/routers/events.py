from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.deps import get_db_session, get_event_service
from app.schemas.events import EventCreateRequest, EventCreateResponse
from app.services.event_service import EventService

router = APIRouter(prefix="/events", tags=["events"])


@router.post("", response_model=EventCreateResponse, status_code=201)
def create_event(
    body: EventCreateRequest,
    db: Session = Depends(get_db_session),
    events: EventService = Depends(get_event_service),
) -> EventCreateResponse:
    row = events.record(
        db,
        event_name=body.event_name,
        project_id=body.project_id,
        customer_id=body.customer_id,
        session_id=body.session_id,
        properties=body.properties,
    )
    db.commit()
    return EventCreateResponse(event_id=row.id, event_name=row.event_name)
