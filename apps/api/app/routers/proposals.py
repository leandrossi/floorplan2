from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models.projects import Project
from app.deps import get_artifact_service, get_db_session, get_proposal_service, require_project_context_access
from app.schemas.proposals import (
    ProposalGenerateRequest,
    ProposalListResponse,
    ProposalSelectionRequest,
    ProposalSelectionResponse,
)
from app.services.project_service import ProjectNotFoundError
from app.services.proposal_service import ProposalGenerationError, ProposalSelectionError, ProposalService
from app.services.review_service import ReviewNotReadyError

router = APIRouter(prefix="/projects", tags=["proposals"])


@router.post("/{project_id}/proposals", response_model=ProposalListResponse)
def generate_proposals(
    project_id: UUID,
    body: ProposalGenerateRequest,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    proposals: ProposalService = Depends(get_proposal_service),
    artifacts=Depends(get_artifact_service),
) -> ProposalListResponse:
    try:
        response = proposals.generate(
            db,
            project_id=project_id,
            artifacts=artifacts,
            security_levels=body.security_levels,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProposalGenerationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ReviewNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return response


@router.get("/{project_id}/proposals", response_model=ProposalListResponse)
def list_proposals(
    project_id: UUID,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    proposals: ProposalService = Depends(get_proposal_service),
    artifacts=Depends(get_artifact_service),
) -> ProposalListResponse:
    try:
        return proposals.list_ready(db, project_id=project_id, artifacts=artifacts)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{project_id}/proposal-selection", response_model=ProposalSelectionResponse)
def select_proposal(
    project_id: UUID,
    body: ProposalSelectionRequest,
    _project: Project = Depends(require_project_context_access),
    db: Session = Depends(get_db_session),
    proposals: ProposalService = Depends(get_proposal_service),
) -> ProposalSelectionResponse:
    try:
        response = proposals.select(db, project_id=project_id, proposal_id=body.proposal_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProposalSelectionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db.commit()
    return response
