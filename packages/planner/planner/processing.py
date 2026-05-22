from __future__ import annotations

from pathlib import Path
from typing import Callable

from planner.contracts import ProcessingRequest, ProcessingResult
from planner.errors import PlannerProcessingError
from planner.workspaces import _from_contract

from services.floorplan_processing_service import FloorplanProcessingService


class ProcessingPlanner:
    def __init__(self, service: FloorplanProcessingService | None = None) -> None:
        self._service = service or FloorplanProcessingService()

    def save_upload(self, workspace, filename: str, raw_bytes: bytes) -> str:
        from planner.contracts import UploadInput
        from planner.workspaces import WorkspacePlanner

        upload = UploadInput(workspace=workspace, filename=filename, raw_bytes=raw_bytes)
        return WorkspacePlanner(self._service.workspace_service).save_upload(upload)

    def run(
        self,
        request: ProcessingRequest,
        progress_cb: Callable[[float, str], None] | None = None,
    ) -> ProcessingResult:
        workspace = _from_contract(request.workspace)
        try:
            result = self._service.process_existing_upload(
                workspace,
                upload_path=Path(request.upload_path),
                progress_cb=progress_cb,
            )
        except Exception as exc:
            raise PlannerProcessingError(str(exc)) from exc

        return ProcessingResult(
            session_id=result.session_id,
            workspace_path=result.workspace_path,
            upload_path=result.upload_path,
            base_image_path=result.base_image_path,
            review_bundle_path=result.review_bundle_path,
            preview_paths=dict(result.preview_paths),
            status=result.status.value,
            step04_dir=result.step04_dir,
            error_message=result.error_message,
        )
