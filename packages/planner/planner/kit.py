from __future__ import annotations

from domain.contracts import ProposalViewModel
from planner.contracts import KitBuildRequest, KitBuildResult

from services.kit_service import KitService


class KitPlanner:
    def __init__(self, service: KitService | None = None) -> None:
        self._service = service or KitService()

    def build(self, request: KitBuildRequest) -> KitBuildResult:
        proposal = ProposalViewModel(
            security_level=request.proposal.security_level,
            devices=list(request.proposal.devices),
            overlay_path=request.proposal.overlay_path,
            counts_by_type=dict(request.proposal.counts_by_type),
            proposal_summary=request.proposal.proposal_summary,
            proposal_path=request.proposal.proposal_path,
            report_path=request.proposal.report_path,
            grid_h=request.proposal.grid_h,
            grid_w=request.proposal.grid_w,
        )
        result = self._service.build(proposal)
        return KitBuildResult(
            items=list(result.items),
            hero_summary=result.hero_summary,
            cta_payload=dict(result.cta_payload),
            level_label=result.level_label,
        )
