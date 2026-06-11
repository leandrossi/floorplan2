from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import AuthenticatedActor, get_assistant_admin_service, get_db_session, require_roles
from app.schemas.assistant_admin import (
    AssistantConfigResponse,
    AssistantFaqEntryCreateRequest,
    AssistantFaqEntryResponse,
    AssistantFaqEntryUpdateRequest,
    AssistantPromptResponse,
    AssistantPromptUpdateRequest,
)
from app.services.assistant_admin_service import (
    AssistantAdminConflictError,
    AssistantAdminNotFoundError,
    AssistantAdminService,
)

require_admin_or_supervisor = require_roles("admin", "supervisor")

router = APIRouter(
    prefix="/admin/assistant",
    tags=["admin-assistant"],
    dependencies=[Depends(require_admin_or_supervisor)],
)


@router.get("", response_model=AssistantConfigResponse)
def get_assistant_config(
    db: Session = Depends(get_db_session),
    admin: AssistantAdminService = Depends(get_assistant_admin_service),
) -> AssistantConfigResponse:
    return admin.get_config(db)


@router.put("/prompt", response_model=AssistantPromptResponse)
def update_assistant_prompt(
    body: AssistantPromptUpdateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    admin: AssistantAdminService = Depends(get_assistant_admin_service),
) -> AssistantPromptResponse:
    response = admin.update_prompt(db, body, actor_identifier=actor.identifier)
    db.commit()
    return response


@router.post("/faq-entries", response_model=AssistantFaqEntryResponse, status_code=201)
def create_faq_entry(
    body: AssistantFaqEntryCreateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    admin: AssistantAdminService = Depends(get_assistant_admin_service),
) -> AssistantFaqEntryResponse:
    try:
        response = admin.create_entry(db, body, actor_identifier=actor.identifier)
    except AssistantAdminConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    return response


@router.patch("/faq-entries/{entry_id}", response_model=AssistantFaqEntryResponse)
def update_faq_entry(
    entry_id: UUID,
    body: AssistantFaqEntryUpdateRequest,
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(require_admin_or_supervisor),
    admin: AssistantAdminService = Depends(get_assistant_admin_service),
) -> AssistantFaqEntryResponse:
    try:
        response = admin.update_entry(db, entry_id, body, actor_identifier=actor.identifier)
    except AssistantAdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    db.commit()
    return response


@router.delete("/faq-entries/{entry_id}", status_code=204)
def delete_faq_entry(
    entry_id: UUID,
    db: Session = Depends(get_db_session),
    admin: AssistantAdminService = Depends(get_assistant_admin_service),
) -> None:
    try:
        admin.delete_entry(db, entry_id)
    except AssistantAdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    db.commit()
