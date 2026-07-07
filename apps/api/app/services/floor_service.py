from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models.project_floor import DEFAULT_FLOOR_LABELS, ProjectFloor
from app.db.models.projects import Project
from app.services.floor_invalidation_service import FloorInvalidationService
from app.services.project_service import ProjectNotFoundError, ProjectService


class FloorCountError(Exception):
    pass


class FloorLockedError(Exception):
    pass


class FloorSourceError(Exception):
    pass


class FloorsNotReadyError(Exception):
    def __init__(
        self,
        floor_ids: list[uuid.UUID],
        message: str = "Floors not ready",
        *,
        processed_floor_ids: list[uuid.UUID] | None = None,
    ) -> None:
        self.floor_ids = floor_ids
        self.processed_floor_ids = processed_floor_ids or []
        super().__init__(message)


GLOBAL_SOURCE_TYPES = frozenset({"upload", "drawn", "template", "generated"})
PROCESSED_FLOOR_STATUSES = frozenset({"ready_for_review", "approved"})


class FloorService:
    def __init__(
        self,
        project_service: ProjectService | None = None,
        invalidation: FloorInvalidationService | None = None,
    ) -> None:
        self._projects = project_service or ProjectService()
        self._invalidation = invalidation or FloorInvalidationService()

    def list_floors(self, db: Session, project_id: uuid.UUID) -> list[ProjectFloor]:
        return (
            db.query(ProjectFloor)
            .filter(ProjectFloor.project_id == project_id)
            .order_by(ProjectFloor.floor_index.asc())
            .all()
        )

    def get_floor(self, db: Session, project_id: uuid.UUID, floor_id: uuid.UUID) -> ProjectFloor:
        floor = (
            db.query(ProjectFloor)
            .filter(ProjectFloor.project_id == project_id, ProjectFloor.id == floor_id)
            .first()
        )
        if floor is None:
            raise ProjectNotFoundError(str(floor_id))
        return floor

    def is_multifloor_project(self, db: Session, project: Project) -> bool:
        return len(self.list_floors(db, project.id)) > 0

    def setup_floors(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor_count: int,
        main_floor_index: int = 0,
    ) -> list[ProjectFloor]:
        if floor_count < 1 or floor_count > 3:
            raise FloorCountError("floor_count must be between 1 and 3.")
        if main_floor_index < 0 or main_floor_index >= floor_count:
            raise FloorCountError("main_floor_index out of range.")

        project = self._projects.get(db, project_id)
        if project.floors_locked:
            raise FloorLockedError("Floor count cannot change after processing has started.")

        existing = self.list_floors(db, project_id)
        if existing and any(f.status not in ("pending_source",) for f in existing):
            raise FloorLockedError("Floor count cannot change after processing has started.")

        for floor in existing:
            db.delete(floor)
        db.flush()

        floors: list[ProjectFloor] = []
        for index in range(floor_count):
            floor = ProjectFloor(
                project_id=project_id,
                floor_index=index,
                label=DEFAULT_FLOOR_LABELS[index] if index < len(DEFAULT_FLOOR_LABELS) else f"Planta {index}",
                is_main_floor=index == main_floor_index,
                status="pending_source",
            )
            db.add(floor)
            floors.append(floor)

        project.main_floor_index = main_floor_index
        project.global_source_type = None
        db.flush()
        return floors

    def set_global_source(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        source_type: str,
    ) -> list[ProjectFloor]:
        if source_type not in GLOBAL_SOURCE_TYPES:
            raise FloorSourceError(f"Invalid source_type: {source_type}")

        project = self._projects.get(db, project_id)
        floors = self.list_floors(db, project_id)
        if not floors:
            raise FloorCountError("Configure floor count before selecting a source.")

        reprocessing = project.floors_locked or any(f.status not in ("pending_source",) for f in floors)
        if reprocessing:
            self._invalidation.invalidate_project_downstream(db, project)
            for floor in floors:
                self._invalidation.mark_floor_stale_reviews(db, project_id=project_id, floor_id=floor.id)
                floor.status = "pending_source"
                floor.template_id = None

        project.global_source_type = source_type
        for floor in floors:
            floor.source_type = source_type
            floor.status = "pending_source"
            floor.template_id = None

        db.flush()
        return floors

    def set_floor_template_selection(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        floor_id: uuid.UUID,
        template_id: str,
    ) -> ProjectFloor:
        project = self._projects.get(db, project_id)
        floor = self.get_floor(db, project_id, floor_id)
        if project.global_source_type != "template":
            raise FloorSourceError("Project source is not template.")

        if floor.status not in ("pending_source", "source_configured"):
            self.prepare_floor_source_replacement(db, project, floor)

        floor.template_id = template_id
        floor.status = "source_configured"
        db.flush()
        return floor

    def mark_floor_upload_configured(self, db: Session, floor: ProjectFloor) -> None:
        floor.status = "source_configured"
        db.flush()

    def mark_floor_draw_configured(self, db: Session, floor: ProjectFloor) -> None:
        floor.status = "source_configured"
        db.flush()

    def prepare_floor_source_replacement(self, db: Session, project: Project, floor: ProjectFloor) -> None:
        if floor.status not in PROCESSED_FLOOR_STATUSES:
            return
        self._invalidation.invalidate_project_downstream(db, project)
        self._invalidation.mark_floor_stale_reviews(db, project_id=project.id, floor_id=floor.id)
        floor.status = "pending_source"
        floor.template_id = None
        db.flush()

    def all_floors_source_configured(self, db: Session, project_id: uuid.UUID) -> bool:
        floors = self.list_floors(db, project_id)
        if not floors:
            return False
        return all(f.status == "source_configured" for f in floors)

    def lock_floors(self, db: Session, project: Project) -> None:
        project.floors_locked = True
        db.flush()

    def set_floor_status(self, db: Session, floor: ProjectFloor, status: str) -> None:
        floor.status = status
        db.flush()

    def main_floor(self, db: Session, project_id: uuid.UUID) -> ProjectFloor | None:
        return (
            db.query(ProjectFloor)
            .filter(ProjectFloor.project_id == project_id, ProjectFloor.is_main_floor.is_(True))
            .first()
        )
