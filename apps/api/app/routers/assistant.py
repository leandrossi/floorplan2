from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db.models.projects import Project
from app.deps import get_artifact_service, get_assistant_service, get_db_session, require_project_context_access
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services.assistant_service import (
    AssistantRateLimitError,
    AssistantService,
    AssistantUnavailableError,
)

router = APIRouter(prefix="/projects", tags=["assistant"])


@router.post("/{project_id}/assistant/messages", response_model=AssistantChatResponse)
def send_assistant_message(
    project_id: UUID,
    body: AssistantChatRequest,
    request: Request,
    project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    assistant: AssistantService = Depends(get_assistant_service),
    artifacts=Depends(get_artifact_service),
) -> AssistantChatResponse:
    if project.entry_context != "self_serve":
        raise HTTPException(status_code=403, detail="Assistant is only available for self-serve projects.")

    client_key = f"{project_id}:{request.client.host if request.client else 'unknown'}"
    try:
        response = assistant.chat(
            db,
            project=project,
            body=body,
            artifacts=artifacts,
            client_key=client_key,
        )
    except AssistantRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except AssistantUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Assistant request failed.") from exc

    db.commit()
    return response
