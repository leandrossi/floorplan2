from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models.floorplan_upload import FloorplanUpload
from app.db.models.planner_run import PlannerRun
from app.db.models.projects import Project
from app.db.models.properties import Property


class ProjectNotFoundError(Exception):
    pass


class ProjectService:
    def create_self_serve(
        self,
        db: Session,
        *,
        entry_context: str = "self_serve",
        customer_id: uuid.UUID | None = None,
        property_id: uuid.UUID | None = None,
    ) -> Project:
        if entry_context != "self_serve":
            raise ValueError("Self-serve project creation only supports self_serve entry context.")
        project = Project(
            entry_context=entry_context,
            status="started",
            current_step="qualification",
            customer_id=customer_id,
            property_id=property_id,
        )
        db.add(project)
        db.flush()
        return project

    def get(self, db: Session, project_id: uuid.UUID) -> Project:
        project = db.get(Project, project_id)
        if project is None:
            raise ProjectNotFoundError(str(project_id))
        return project

    def save_qualification(
        self,
        db: Session,
        project_id: uuid.UUID,
        *,
        property_type: str | None = None,
        occupancy_type: str | None = None,
        objective: str | None = None,
        city_area: str | None = None,
    ) -> tuple[Project, Property]:
        project = self.get(db, project_id)
        prop: Property | None = None
        if project.property_id:
            prop = db.get(Property, project.property_id)

        if prop is None:
            prop = Property(customer_id=project.customer_id)
            db.add(prop)
            db.flush()
            project.property_id = prop.id

        if property_type is not None:
            prop.property_type = property_type
        if occupancy_type is not None:
            prop.occupancy_type = occupancy_type
        if objective is not None:
            prop.objective = objective
        if city_area is not None:
            prop.city_area = city_area

        project.status = "qualified"
        project.current_step = "upload"
        db.flush()
        return project, prop

    def set_status(self, db: Session, project: Project, status: str, *, current_step: str | None = None) -> Project:
        project.status = status
        if current_step is not None:
            project.current_step = current_step
        db.flush()
        return project

    def latest_upload(self, db: Session, project_id: uuid.UUID) -> FloorplanUpload | None:
        return (
            db.query(FloorplanUpload)
            .filter(FloorplanUpload.project_id == project_id)
            .order_by(FloorplanUpload.created_at.desc())
            .first()
        )

    def latest_planner_run(self, db: Session, project_id: uuid.UUID) -> PlannerRun | None:
        return (
            db.query(PlannerRun)
            .filter(PlannerRun.project_id == project_id)
            .order_by(PlannerRun.created_at.desc())
            .first()
        )
