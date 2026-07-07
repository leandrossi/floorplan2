from __future__ import annotations

import base64
import json
import sys
from collections.abc import Generator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.deps import get_planner_orchestrator, get_storage, get_storage_root
from app.main import app
from app.services.planner_orchestrator import PlannerOrchestrator, PlannerRunOutcome


@pytest.fixture
def db_engine():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine) -> Generator[Session, None, None]:
    session_factory = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def fake_orchestrator() -> PlannerOrchestrator:
    from planner.contracts import (
        PlannerWorkspace,
        ProposalBuildResult,
        ReviewApprovalResult,
        ReviewValidationResult,
        RiskBuildResult,
    )

    class FakeWorkspacePlanner:
        def get_or_create(self, session_id: str | None = None) -> PlannerWorkspace:
            sid = session_id or "testsession"
            root = f"/tmp/session_{sid}"
            return PlannerWorkspace(
                session_id=sid,
                root=root,
                input_dir=f"{root}/input",
                processing_dir=f"{root}/processing",
                review_dir=f"{root}/review",
                proposal_dir=f"{root}/proposal",
                exports_dir=f"{root}/exports",
            )

    def _fake_run(*, workspace, upload_path, progress_cb=None) -> PlannerRunOutcome:
        review_dir = Path(workspace.review_dir)
        review_dir.mkdir(parents=True, exist_ok=True)
        bundle_path = review_dir / "review_bundle.json"
        preview_path = review_dir / "floor_like_preview.png"
        bundle_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "grid_shape": [1, 1],
                    "cell_size_m": 0.05,
                    "struct": [[0]],
                    "rooms": [[0]],
                    "rooms_inferred": [[0]],
                }
            ),
            encoding="utf-8",
        )
        preview_path.write_bytes(
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
            )
        )
        return PlannerRunOutcome(
            status="succeeded",
            review_bundle_path=str(bundle_path),
            review_preview_path=str(preview_path),
            roboflow_json_path=None,
        )

    def _fake_validate(
        *,
        review_bundle_path,
        struct_patch,
        main_entry,
        electric_board,
        require_markers=True,
    ) -> ReviewValidationResult:
        blocking = []
        if require_markers and main_entry is None:
            blocking.append("Main entry marker is required.")
        if require_markers and electric_board is None:
            blocking.append("Electric board marker is required.")
        return ReviewValidationResult(
            blocking_errors=blocking,
            warnings=["planner warning hidden from customer proposals"],
            checklist=[
                {
                    "id": "markers",
                    "label": "Required markers",
                    "ok": not blocking,
                    "blocks_proposal": True,
                    "detail": None if not blocking else "Missing required markers.",
                }
            ],
        )

    def _fake_approve(
        *,
        review_bundle_path,
        review_dir,
        struct_patch,
        main_entry,
        electric_board,
        require_markers=True,
    ) -> ReviewApprovalResult:
        validation = _fake_validate(
            review_bundle_path=review_bundle_path,
            struct_patch=struct_patch,
            main_entry=main_entry,
            electric_board=electric_board,
            require_markers=require_markers,
        )
        if validation.blocking_errors:
            return ReviewApprovalResult(
                approved=False,
                review_bundle_path=review_bundle_path,
                review_approved_path=None,
                main_entry=main_entry,
                electric_board=electric_board,
                corrected_preview_path=None,
                blocking_errors=validation.blocking_errors,
                warnings=validation.warnings,
                checklist=validation.checklist,
            )
        return ReviewApprovalResult(
            approved=True,
            review_bundle_path=review_bundle_path,
            review_approved_path=f"{review_dir}/review_approved.json",
            main_entry=main_entry,
            electric_board=electric_board,
            corrected_preview_path=f"{review_dir}/corrected_preview.png",
            blocking_errors=[],
            warnings=validation.warnings,
            checklist=validation.checklist,
        )

    def _fake_risk(*, review_bundle_path, review_approved_path, output_path) -> RiskBuildResult:
        return RiskBuildResult(
            base_plan_path=None,
            risk_overlay_path=output_path,
            legend=[{"level": "medium", "label": "Medium risk"}],
            summary_text="Main access and utility areas have elevated risk.",
            details=["Main entry should receive coverage."],
        )

    def _fake_proposal(
        *,
        workspace,
        review_bundle_path,
        review_approved_path,
        security_level,
        progress_cb=None,
    ) -> ProposalBuildResult:
        counts = {
            "min": {"panel": 1, "keyboard": 1},
            "optimal": {"panel": 1, "keyboard": 1, "magnetic": 2},
            "max": {"panel": 1, "keyboard": 1, "magnetic": 2, "pir": 2},
        }[security_level]
        devices = []
        for device_type, quantity in counts.items():
            for idx in range(quantity):
                device_idx = len(devices)
                devices.append(
                    {
                        "id": f"{device_type}_{idx + 1}",
                        "device_type": device_type,
                        "label": f"{device_type} {idx + 1}",
                        "cell": [device_idx % 10, (device_idx + 1) % 12],
                    }
                )
        return ProposalBuildResult(
            security_level=security_level,
            devices=devices,
            overlay_path=f"{workspace.proposal_dir}/{security_level}_overlay.png",
            counts_by_type=counts,
            proposal_summary=f"{security_level} package with {len(devices)} devices.",
            proposal_path=f"{workspace.proposal_dir}/{security_level}_proposal.json",
            report_path=f"{workspace.proposal_dir}/{security_level}_report.json",
            grid_h=10,
            grid_w=12,
        )

    return PlannerOrchestrator(
        workspace_planner=FakeWorkspacePlanner(),
        run_processing_fn=_fake_run,
        validate_review_fn=_fake_validate,
        approve_review_fn=_fake_approve,
        build_risk_fn=_fake_risk,
        build_proposal_fn=_fake_proposal,
    )


@pytest.fixture
def client(db_engine, tmp_path, fake_orchestrator) -> Generator[TestClient, None, None]:
    get_settings.cache_clear()
    get_storage_root.cache_clear()

    session_factory = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    storage_root = tmp_path / "storage"

    def override_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    def override_storage():
        from app.adapters.storage.local import LocalStorageAdapter

        return LocalStorageAdapter(storage_root)

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_storage] = override_storage
    app.dependency_overrides[get_planner_orchestrator] = lambda: fake_orchestrator

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    get_settings.cache_clear()
    get_storage_root.cache_clear()
