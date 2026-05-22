"""Bridge API project/run IDs to planner wrappers."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Callable
from uuid import UUID

if TYPE_CHECKING:
    from planner.contracts import PlannerWorkspace, ProcessingResult
    from planner.workspaces import WorkspacePlanner

_REPO_ROOT = Path(__file__).resolve().parents[4]


def _ensure_planner_path() -> None:
    for relative in ("src", "packages/planner", "vendor/acala_engine/src"):
        path = str(_REPO_ROOT / relative)
        if path not in sys.path:
            sys.path.insert(0, path)


@dataclass
class PlannerRunOutcome:
    status: str
    review_bundle_path: str | None = None
    review_preview_path: str | None = None
    roboflow_json_path: str | None = None
    error_code: str | None = None
    error_message: str | None = None


ProgressCallback = Callable[[float, str], None]


class PlannerOrchestrator:
    """Maps API identifiers to planner workspace operations."""

    def __init__(
        self,
        workspace_planner: WorkspacePlanner | None = None,
        run_processing_fn: Callable[..., PlannerRunOutcome] | None = None,
    ) -> None:
        self._workspace_planner = workspace_planner
        self._run_processing_fn = run_processing_fn

    def _planner(self) -> WorkspacePlanner:
        if self._workspace_planner is not None:
            return self._workspace_planner
        _ensure_planner_path()
        from planner.workspaces import WorkspacePlanner

        self._workspace_planner = WorkspacePlanner()
        return self._workspace_planner

    def workspace_for_project(self, project_id: UUID, planner_run_id: UUID | None = None) -> PlannerWorkspace:
        session_id = planner_run_id.hex if planner_run_id else project_id.hex
        return self._planner().get_or_create(session_id=session_id.replace("-", ""))

    def run_processing(
        self,
        *,
        workspace: PlannerWorkspace,
        upload_path: str,
        progress_cb: ProgressCallback | None = None,
    ) -> PlannerRunOutcome:
        if self._run_processing_fn is not None:
            return self._run_processing_fn(
                workspace=workspace,
                upload_path=upload_path,
                progress_cb=progress_cb,
            )

        _ensure_planner_path()
        from planner.contracts import ProcessingRequest
        from planner.processing import ProcessingPlanner

        planner = ProcessingPlanner()
        result = planner.run(
            ProcessingRequest(workspace=workspace, upload_path=upload_path),
            progress_cb=progress_cb,
        )
        if result.status != "succeeded":
            return PlannerRunOutcome(
                status="failed",
                error_code="processing_failed",
                error_message=result.error_message or "Processing failed.",
            )

        review_preview = result.preview_paths.get("review_preview")
        roboflow = None
        roboflow_candidate = Path(workspace.processing_dir) / "roboflow" / "result_workflow_final.json"
        if roboflow_candidate.is_file():
            roboflow = str(roboflow_candidate)

        return PlannerRunOutcome(
            status="succeeded",
            review_bundle_path=result.review_bundle_path,
            review_preview_path=review_preview,
            roboflow_json_path=roboflow,
        )
