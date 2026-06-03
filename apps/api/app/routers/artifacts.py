from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.deps import get_artifact_service, get_db_session
from app.services.artifact_service import ArtifactAccessError, ArtifactNotFoundError, ArtifactService

router = APIRouter(prefix="/artifacts", tags=["artifacts"])


@router.get("/{artifact_id}/content")
def get_artifact_content(
    artifact_id: UUID,
    token: str,
    db: Session = Depends(get_db_session),
    artifacts: ArtifactService = Depends(get_artifact_service),
) -> Response:
    try:
        artifact, data = artifacts.read_artifact(db, artifact_id, token)
    except ArtifactNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ArtifactAccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Artifact object not found.") from exc

    return Response(content=data, media_type=artifact.mime_type or "application/octet-stream")
