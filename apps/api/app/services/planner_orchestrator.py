"""Phase 2 stub: bridge API project/run IDs to planner wrappers (Phase 3 persists state)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from planner.contracts import PlannerWorkspace
    from planner.workspaces import WorkspacePlanner

_REPO_ROOT = Path(__file__).resolve().parents[4]


def _ensure_planner_path() -> None:
    for relative in ("src", "packages/planner", "vendor/acala_engine/src"):
        path = str(_REPO_ROOT / relative)
        if path not in sys.path:
            sys.path.insert(0, path)


class PlannerOrchestrator:
    """Maps API identifiers to planner workspace operations."""

    def __init__(self, workspace_planner: WorkspacePlanner | None = None) -> None:
        self._workspace_planner = workspace_planner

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
