from types import SimpleNamespace
from uuid import uuid4

from app.services.planner_orchestrator import PlannerOrchestrator, PlannerRunOutcome


def test_orchestrator_creates_workspace_for_project() -> None:
    project_id = uuid4()
    expected = SimpleNamespace(
        session_id=project_id.hex.replace("-", ""),
        root="/tmp/session_x",
        review_dir="/tmp/session_x/review",
    )

    class FakeWorkspacePlanner:
        def get_or_create(self, session_id: str | None = None) -> SimpleNamespace:
            assert session_id == expected.session_id
            return expected

    orchestrator = PlannerOrchestrator(workspace_planner=FakeWorkspacePlanner())
    workspace = orchestrator.workspace_for_project(project_id)

    assert workspace.session_id == expected.session_id
    assert workspace.root == expected.root


def test_orchestrator_fake_run_processing() -> None:
    def fake_run(*, workspace, upload_path, progress_cb=None) -> PlannerRunOutcome:
        assert upload_path.endswith(".png")
        return PlannerRunOutcome(status="succeeded", review_bundle_path="/tmp/bundle.json")

    orchestrator = PlannerOrchestrator(run_processing_fn=fake_run)
    ws = SimpleNamespace(review_dir="/tmp/review")
    outcome = orchestrator.run_processing(workspace=ws, upload_path="/tmp/plan.png")
    assert outcome.status == "succeeded"
