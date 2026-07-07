import json
from pathlib import Path

from planner.contracts import ReviewApprovalRequest, ReviewValidationRequest
from planner.review import ReviewPlanner


def test_review_validation_returns_structured_result(review_bundle_path: Path) -> None:
    planner = ReviewPlanner()
    result = planner.validate(
        ReviewValidationRequest(
            review_bundle_path=str(review_bundle_path),
            struct_patch=[],
            main_entry=None,
            electric_board=None,
            require_markers=False,
        )
    )
    assert isinstance(result.blocking_errors, list)
    assert isinstance(result.warnings, list)
    assert isinstance(result.checklist, list)

def test_review_approval_can_skip_floor_local_markers_for_multifloor_upper_floor(tmp_path: Path) -> None:
    review_dir = tmp_path / "review"
    review_dir.mkdir()
    bundle_path = review_dir / "review_bundle.json"
    bundle_path.write_text(
        json.dumps(
            {
                "version": 1,
                "step04_dir": str(tmp_path / "step04"),
                "cell_size_m": 0.05,
                "struct": [
                    [0, 0, 0, 0, 0],
                    [0, 1, 1, 1, 0],
                    [0, 1, 4, 1, 0],
                    [0, 1, 1, 1, 0],
                    [0, 0, 0, 0, 0],
                ],
            }
        ),
        encoding="utf-8",
    )

    planner = ReviewPlanner()
    blocked = planner.approve(
        ReviewApprovalRequest(
            review_bundle_path=str(bundle_path),
            review_dir=str(review_dir),
            struct_patch=[],
            main_entry=None,
            electric_board=[2, 2],
            require_markers=True,
        )
    )
    assert blocked.approved is False
    assert any("main_entry is required" in error for error in blocked.blocking_errors)

    approved = planner.approve(
        ReviewApprovalRequest(
            review_bundle_path=str(bundle_path),
            review_dir=str(review_dir),
            struct_patch=[],
            main_entry=None,
            electric_board=[2, 2],
            require_markers=False,
        )
    )
    assert approved.approved is True
    assert approved.main_entry is None
    assert approved.electric_board == [2, 2]
