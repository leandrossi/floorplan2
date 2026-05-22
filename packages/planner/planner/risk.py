from __future__ import annotations

from pathlib import Path

from planner.contracts import RiskBuildRequest, RiskBuildResult

from services.risk_service import RiskService


class RiskPlanner:
    def __init__(self, service: RiskService | None = None) -> None:
        self._service = service or RiskService()

    def build(self, request: RiskBuildRequest) -> RiskBuildResult:
        result = self._service.build(
            review_bundle_path=Path(request.review_bundle_path),
            review_approved_path=Path(request.review_approved_path),
            output_path=Path(request.output_path),
        )
        return RiskBuildResult(
            base_plan_path=result.base_plan_path,
            risk_overlay_path=result.risk_overlay_path,
            legend=list(result.legend),
            summary_text=result.summary_text,
            details=list(result.details),
        )
