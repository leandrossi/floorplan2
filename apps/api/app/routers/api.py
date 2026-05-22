from fastapi import APIRouter

from app.routers import events, planner_runs, projects, uploads

api_router = APIRouter(prefix="/api")
api_router.include_router(projects.router)
api_router.include_router(uploads.router)
api_router.include_router(planner_runs.router)
api_router.include_router(events.router)
