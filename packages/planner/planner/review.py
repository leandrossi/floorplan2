from __future__ import annotations

from pathlib import Path

from planner.contracts import (
    ReviewApprovalRequest,
    ReviewApprovalResult,
    ReviewValidationRequest,
    ReviewValidationResult,
)

from services.review_service import ReviewService


class ReviewPlanner:
    def __init__(self, service: ReviewService | None = None) -> None:
        self._service = service or ReviewService()

    def validate(self, request: ReviewValidationRequest) -> ReviewValidationResult:
        state = self._service.build_validation_state(
            bundle_path=Path(request.review_bundle_path),
            struct_patch=request.struct_patch,
            main_entry=request.main_entry,
            electric_board=request.electric_board,
            require_markers=request.require_markers,
        )
        return ReviewValidationResult(
            blocking_errors=list(state["blocking_errors"]),
            warnings=list(state["warnings"]),
            checklist=[
                {
                    "id": item.id,
                    "label": item.label,
                    "ok": item.ok,
                    "blocks_proposal": item.blocks_proposal,
                    "detail": item.detail,
                }
                for item in state["checklist"]
            ],
            error_cells=_cell_list(state["error_cells"]),
            warning_short_cells=_cell_list(state["warning_short_cells"]),
            warning_long_cells=_cell_list(state["warning_long_cells"]),
        )

    def approve(self, request: ReviewApprovalRequest) -> ReviewApprovalResult:
        result = self._service.approve(
            bundle_path=Path(request.review_bundle_path),
            review_dir=Path(request.review_dir),
            struct_patch=request.struct_patch,
            main_entry=request.main_entry,
            electric_board=request.electric_board,
            require_markers=request.require_markers,
        )
        return ReviewApprovalResult(
            approved=result.approved,
            review_bundle_path=result.review_bundle_path,
            review_approved_path=result.review_approved_path,
            main_entry=result.main_entry,
            electric_board=result.electric_board,
            corrected_preview_path=result.corrected_preview_path,
            blocking_errors=list(result.blocking_errors),
            warnings=list(result.warnings),
            checklist=list(result.checklist),
            error_cells=list(result.error_cells),
            warning_short_cells=list(result.warning_short_cells),
            warning_long_cells=list(result.warning_long_cells),
        )


def _cell_list(cells: set[tuple[int, int]]) -> list[list[int]]:
    return [[int(row), int(col)] for row, col in sorted(cells)]
