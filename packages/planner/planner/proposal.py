from __future__ import annotations

from pathlib import Path
from typing import Callable

from domain.enums import SecurityLevel
from planner.contracts import ProposalBuildRequest, ProposalBuildResult
from planner.workspaces import _from_contract

from services.proposal_service import ProposalService


class ProposalPlanner:
    def __init__(self, service: ProposalService | None = None) -> None:
        self._service = service or ProposalService()

    def build(
        self,
        request: ProposalBuildRequest,
        progress_cb: Callable[[float, str], None] | None = None,
    ) -> ProposalBuildResult:
        level = SecurityLevel.from_planner_code(request.security_level)
        result = self._service.build(
            workspace=_from_contract(request.workspace),
            review_bundle_path=Path(request.review_bundle_path),
            review_approved_path=Path(request.review_approved_path),
            level=level,
            progress_cb=progress_cb,
        )
        return ProposalBuildResult(
            security_level=result.security_level,
            devices=list(result.devices),
            overlay_path=result.overlay_path,
            counts_by_type=dict(result.counts_by_type),
            proposal_summary=result.proposal_summary,
            proposal_path=result.proposal_path,
            report_path=result.report_path,
            grid_h=result.grid_h,
            grid_w=result.grid_w,
        )
