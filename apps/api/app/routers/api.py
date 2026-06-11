from fastapi import APIRouter

from app.routers import (
    admin,
    artifacts,
    assistant,
    assistant_admin,
    checkout,
    drawn,
    events,
    planner_runs,
    pricing,
    projects,
    proposals,
    reviews,
    risk,
    sales,
    uploads,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(admin.router)
api_router.include_router(assistant_admin.router)
api_router.include_router(assistant.router)
api_router.include_router(sales.router)
api_router.include_router(artifacts.router)
api_router.include_router(projects.router)
api_router.include_router(uploads.router)
api_router.include_router(drawn.router)
api_router.include_router(planner_runs.router)
api_router.include_router(reviews.router)
api_router.include_router(risk.router)
api_router.include_router(proposals.router)
api_router.include_router(pricing.router)
api_router.include_router(checkout.router)
api_router.include_router(events.router)
