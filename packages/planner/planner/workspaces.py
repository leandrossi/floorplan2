from __future__ import annotations

from pathlib import Path

from planner.contracts import PlannerWorkspace, UploadInput

from services.workspace_service import SessionWorkspace, WorkspaceService


def _to_contract(workspace: SessionWorkspace) -> PlannerWorkspace:
    return PlannerWorkspace(
        session_id=workspace.session_id,
        root=str(workspace.root),
        input_dir=str(workspace.input_dir),
        processing_dir=str(workspace.processing_dir),
        review_dir=str(workspace.review_dir),
        proposal_dir=str(workspace.proposal_dir),
        exports_dir=str(workspace.exports_dir),
    )


def _from_contract(workspace: PlannerWorkspace) -> SessionWorkspace:
    root = Path(workspace.root)
    return SessionWorkspace(
        session_id=workspace.session_id,
        root=root,
        input_dir=Path(workspace.input_dir),
        processing_dir=Path(workspace.processing_dir),
        review_dir=Path(workspace.review_dir),
        proposal_dir=Path(workspace.proposal_dir),
        exports_dir=Path(workspace.exports_dir),
    )


class WorkspacePlanner:
    def __init__(self, service: WorkspaceService | None = None) -> None:
        self._service = service or WorkspaceService()

    def create_session_id(self) -> str:
        return self._service.create_session_id()

    def get_or_create(self, session_id: str | None = None) -> PlannerWorkspace:
        return _to_contract(self._service.get_or_create(session_id))

    def save_upload(self, upload: UploadInput) -> str:
        workspace = _from_contract(upload.workspace)
        path = self._service.save_upload(workspace, upload.filename, upload.raw_bytes)
        return str(path)
