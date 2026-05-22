from pathlib import Path

from planner.contracts import ReviewValidationRequest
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
