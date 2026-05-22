from __future__ import annotations

from collections.abc import Generator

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
    from planner.contracts import PlannerWorkspace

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
        return PlannerRunOutcome(
            status="succeeded",
            review_bundle_path=f"{workspace.review_dir}/review_bundle.json",
            review_preview_path=f"{workspace.review_dir}/floor_like_preview.png",
            roboflow_json_path=None,
        )

    return PlannerOrchestrator(
        workspace_planner=FakeWorkspacePlanner(),
        run_processing_fn=_fake_run,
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
