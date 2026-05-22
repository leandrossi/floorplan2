from types import SimpleNamespace
from uuid import uuid4

from app.services.planner_orchestrator import PlannerOrchestrator


def test_orchestrator_creates_workspace_for_project() -> None:
    project_id = uuid4()
    expected = SimpleNamespace(
        session_id=project_id.hex.replace("-", ""),
        root="/tmp/session_x",
    )

    class FakeWorkspacePlanner:
        def get_or_create(self, session_id: str | None = None) -> SimpleNamespace:
            assert session_id == expected.session_id
            return expected

    orchestrator = PlannerOrchestrator(workspace_planner=FakeWorkspacePlanner())
    workspace = orchestrator.workspace_for_project(project_id)

    assert workspace.session_id == expected.session_id
    assert workspace.root == expected.root
