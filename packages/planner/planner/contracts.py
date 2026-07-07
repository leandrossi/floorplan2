from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PlannerWorkspace:
    session_id: str
    root: str
    input_dir: str
    processing_dir: str
    review_dir: str
    proposal_dir: str
    exports_dir: str


@dataclass(frozen=True)
class UploadInput:
    workspace: PlannerWorkspace
    filename: str
    raw_bytes: bytes


@dataclass(frozen=True)
class ProcessingRequest:
    workspace: PlannerWorkspace
    upload_path: str


@dataclass
class ProcessingResult:
    session_id: str
    workspace_path: str
    upload_path: str
    base_image_path: str | None = None
    review_bundle_path: str | None = None
    preview_paths: dict[str, str] = field(default_factory=dict)
    status: str = "idle"
    step04_dir: str | None = None
    error_message: str | None = None


@dataclass(frozen=True)
class ReviewValidationRequest:
    review_bundle_path: str
    struct_patch: list[dict[str, int]]
    main_entry: list[int] | None
    electric_board: list[int] | None
    require_markers: bool = True


@dataclass
class ReviewValidationResult:
    blocking_errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checklist: list[dict[str, Any]] = field(default_factory=list)
    error_cells: list[list[int]] = field(default_factory=list)
    warning_short_cells: list[list[int]] = field(default_factory=list)
    warning_long_cells: list[list[int]] = field(default_factory=list)


@dataclass(frozen=True)
class ReviewApprovalRequest:
    review_bundle_path: str
    review_dir: str
    struct_patch: list[dict[str, int]]
    main_entry: list[int] | None
    electric_board: list[int] | None
    require_markers: bool = True


@dataclass
class ReviewApprovalResult:
    approved: bool
    review_bundle_path: str
    review_approved_path: str | None
    main_entry: list[int] | None
    electric_board: list[int] | None
    corrected_preview_path: str | None
    blocking_errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checklist: list[dict[str, Any]] = field(default_factory=list)
    error_cells: list[list[int]] = field(default_factory=list)
    warning_short_cells: list[list[int]] = field(default_factory=list)
    warning_long_cells: list[list[int]] = field(default_factory=list)


@dataclass(frozen=True)
class RiskBuildRequest:
    review_bundle_path: str
    review_approved_path: str
    output_path: str


@dataclass
class RiskBuildResult:
    base_plan_path: str | None
    risk_overlay_path: str | None
    legend: list[dict[str, str]]
    summary_text: str
    details: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProposalBuildRequest:
    workspace: PlannerWorkspace
    review_bundle_path: str
    review_approved_path: str
    security_level: str


@dataclass
class ProposalBuildResult:
    security_level: str
    devices: list[dict[str, Any]]
    overlay_path: str | None
    counts_by_type: dict[str, int]
    proposal_summary: str
    proposal_path: str | None = None
    report_path: str | None = None
    grid_h: int = 0
    grid_w: int = 0


@dataclass(frozen=True)
class KitBuildRequest:
    proposal: ProposalBuildResult


@dataclass
class KitBuildResult:
    items: list[dict[str, Any]]
    hero_summary: str
    cta_payload: dict[str, str] = field(default_factory=dict)
    level_label: str | None = None
