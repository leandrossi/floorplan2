from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.storage.base import StorageAdapter
from app.db.models.artifact import Artifact


class ArtifactService:
    def __init__(self, storage: StorageAdapter) -> None:
        self._storage = storage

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
    ) -> Artifact:
        row = Artifact(
            project_id=project_id,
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
        return self._storage.url_for(artifact.storage_uri)

    def url_for_key(self, storage_key: str) -> str:
        return self._storage.url_for(storage_key)
