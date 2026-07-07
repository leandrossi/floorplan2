"""Bridge API project/run IDs to planner wrappers."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Callable
from uuid import UUID

if TYPE_CHECKING:
    from planner.contracts import (
        PlannerWorkspace,
        ProcessingResult,
        ProposalBuildResult,
        ReviewApprovalResult,
        ReviewValidationResult,
        RiskBuildResult,
    )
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
ReviewValidationFn = Callable[..., "ReviewValidationResult"]
ReviewApprovalFn = Callable[..., "ReviewApprovalResult"]
RiskBuildFn = Callable[..., "RiskBuildResult"]
ProposalBuildFn = Callable[..., "ProposalBuildResult"]


class PlannerOrchestrator:
    """Maps API identifiers to planner workspace operations."""

    def __init__(
        self,
        workspace_planner: WorkspacePlanner | None = None,
        run_processing_fn: Callable[..., PlannerRunOutcome] | None = None,
        validate_review_fn: ReviewValidationFn | None = None,
        approve_review_fn: ReviewApprovalFn | None = None,
        build_risk_fn: RiskBuildFn | None = None,
        build_proposal_fn: ProposalBuildFn | None = None,
    ) -> None:
        self._workspace_planner = workspace_planner
        self._run_processing_fn = run_processing_fn
        self._validate_review_fn = validate_review_fn
        self._approve_review_fn = approve_review_fn
        self._build_risk_fn = build_risk_fn
        self._build_proposal_fn = build_proposal_fn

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

    def validate_review(
        self,
        *,
        review_bundle_path: str,
        struct_patch: list[dict[str, int]],
        main_entry: list[int] | None,
        electric_board: list[int] | None,
        require_markers: bool = True,
    ) -> ReviewValidationResult:
        if self._validate_review_fn is not None:
            return self._validate_review_fn(
                review_bundle_path=review_bundle_path,
                struct_patch=struct_patch,
                main_entry=main_entry,
                electric_board=electric_board,
                require_markers=require_markers,
            )

        _ensure_planner_path()
        from planner.contracts import ReviewValidationRequest
        from planner.review import ReviewPlanner

        return ReviewPlanner().validate(
            ReviewValidationRequest(
                review_bundle_path=review_bundle_path,
                struct_patch=struct_patch,
                main_entry=main_entry,
                electric_board=electric_board,
                require_markers=require_markers,
            )
        )

    def approve_review(
        self,
        *,
        review_bundle_path: str,
        review_dir: str,
        struct_patch: list[dict[str, int]],
        main_entry: list[int] | None,
        electric_board: list[int] | None,
        require_markers: bool = True,
    ) -> ReviewApprovalResult:
        if self._approve_review_fn is not None:
            return self._approve_review_fn(
                review_bundle_path=review_bundle_path,
                review_dir=review_dir,
                struct_patch=struct_patch,
                main_entry=main_entry,
                electric_board=electric_board,
                require_markers=require_markers,
            )

        _ensure_planner_path()
        from planner.contracts import ReviewApprovalRequest
        from planner.review import ReviewPlanner

        return ReviewPlanner().approve(
            ReviewApprovalRequest(
                review_bundle_path=review_bundle_path,
                review_dir=review_dir,
                struct_patch=struct_patch,
                main_entry=main_entry,
                electric_board=electric_board,
                require_markers=require_markers,
            )
        )

    def build_risk(
        self,
        *,
        review_bundle_path: str,
        review_approved_path: str,
        output_path: str,
    ) -> RiskBuildResult:
        if self._build_risk_fn is not None:
            return self._build_risk_fn(
                review_bundle_path=review_bundle_path,
                review_approved_path=review_approved_path,
                output_path=output_path,
            )

        _ensure_planner_path()
        from planner.contracts import RiskBuildRequest
        from planner.risk import RiskPlanner

        return RiskPlanner().build(
            RiskBuildRequest(
                review_bundle_path=review_bundle_path,
                review_approved_path=review_approved_path,
                output_path=output_path,
            )
        )

    def build_proposal(
        self,
        *,
        workspace: PlannerWorkspace,
        review_bundle_path: str,
        review_approved_path: str,
        security_level: str,
        progress_cb: ProgressCallback | None = None,
    ) -> ProposalBuildResult:
        if self._build_proposal_fn is not None:
            return self._build_proposal_fn(
                workspace=workspace,
                review_bundle_path=review_bundle_path,
                review_approved_path=review_approved_path,
                security_level=security_level,
                progress_cb=progress_cb,
            )

        _ensure_planner_path()
        from planner.contracts import ProposalBuildRequest
        from planner.proposal import ProposalPlanner

        return ProposalPlanner().build(
            ProposalBuildRequest(
                workspace=workspace,
                review_bundle_path=review_bundle_path,
                review_approved_path=review_approved_path,
                security_level=security_level,
            ),
            progress_cb=progress_cb,
        )
