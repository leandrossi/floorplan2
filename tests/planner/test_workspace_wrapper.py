from pathlib import Path

from planner.contracts import UploadInput
from planner.workspaces import WorkspacePlanner


def test_workspace_wrapper_creates_expected_directories(tmp_path: Path) -> None:
    planner = WorkspacePlanner()
    planner._service.root = tmp_path  # type: ignore[attr-defined]

    workspace = planner.get_or_create()
    root = Path(workspace.root)

    assert root.name.startswith("session_")
    for subdir in (
        workspace.input_dir,
        workspace.processing_dir,
        workspace.review_dir,
        workspace.proposal_dir,
        workspace.exports_dir,
    ):
        assert Path(subdir).is_dir()

    upload_path = planner.save_upload(
        UploadInput(workspace=workspace, filename="plan.png", raw_bytes=b"fake"),
    )
    assert Path(upload_path).is_file()
