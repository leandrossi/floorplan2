from __future__ import annotations

import hashlib
import hmac
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from sqlalchemy.orm import Session

from app.adapters.storage.base import StorageAdapter
from app.db.models.artifact import Artifact


class ArtifactService:
    def __init__(self, storage: StorageAdapter, *, access_secret: str = "dev-artifact-secret") -> None:
        self._storage = storage
        self._access_secret = access_secret

    def register(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        planner_run_id: uuid.UUID | None,
        kind: str,
        storage_uri: str,
        mime_type: str | None = None,
        checksum_sha256: str | None = None,
        metadata_json: dict[str, Any] | None = None,
        project_floor_id: uuid.UUID | None = None,
    ) -> Artifact:
        row = Artifact(
            project_id=project_id,
            project_floor_id=project_floor_id,
            planner_run_id=planner_run_id,
            kind=kind,
            storage_uri=storage_uri,
            mime_type=mime_type,
            checksum_sha256=checksum_sha256,
            metadata_json=metadata_json,
        )
        db.add(row)
        db.flush()
        return row

    def list_for_project(self, db: Session, project_id: uuid.UUID) -> list[Artifact]:
        return (
            db.query(Artifact)
            .filter(Artifact.project_id == project_id)
            .order_by(Artifact.created_at.desc())
            .all()
        )

    def list_for_run(self, db: Session, planner_run_id: uuid.UUID) -> list[Artifact]:
        return (
            db.query(Artifact)
            .filter(Artifact.planner_run_id == planner_run_id)
            .order_by(Artifact.created_at.desc())
            .all()
        )

    def public_url(self, artifact: Artifact) -> str:
        token = self._artifact_token(artifact)
        return f"/api/artifacts/{artifact.id}/content?token={token}"

    def url_for_key(self, storage_key: str) -> str:
        return self._storage.url_for(storage_key)

    def read_artifact(self, db: Session, artifact_id: uuid.UUID, token: str) -> tuple[Artifact, bytes]:
        artifact = db.get(Artifact, artifact_id)
        if artifact is None:
            raise ArtifactNotFoundError("Artifact not found.")
        if not hmac.compare_digest(token, self._artifact_token(artifact)):
            raise ArtifactAccessError("Invalid artifact access token.")
        try:
            return artifact, self._storage.read_bytes(artifact.storage_uri)
        except FileNotFoundError:
            direct_path = self._direct_path(artifact.storage_uri)
            if direct_path is not None and direct_path.is_file():
                return artifact, direct_path.read_bytes()
            raise

    def _direct_path(self, storage_uri: str) -> Path | None:
        if storage_uri.startswith("file://"):
            return Path(unquote(urlparse(storage_uri).path))
        path = Path(storage_uri)
        return path if path.is_absolute() else None

    def _artifact_token(self, artifact: Artifact) -> str:
        payload = f"{artifact.id}:{artifact.storage_uri}".encode("utf-8")
        return hmac.new(self._access_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


class ArtifactNotFoundError(Exception):
    pass


class ArtifactAccessError(Exception):
    pass
