import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.config import get_settings
from app.logging import configure_logging, request_logging_middleware
from app.routers import api, health

settings = get_settings()
settings.validate_runtime()
configure_logging(settings)
logger = logging.getLogger("app.errors")

app = FastAPI(
    title="Floorplan API",
    version="0.1.0",
    docs_url="/docs" if settings.app_env != "production" else None,
    redoc_url="/redoc" if settings.app_env != "production" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(request_logging_middleware)


@app.exception_handler(OperationalError)
async def database_operational_error_handler(
    request: Request,
    exc: OperationalError,
) -> JSONResponse:
    logger.exception(
        "database unavailable",
        extra={"method": request.method, "path": request.url.path},
        exc_info=exc,
    )
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database is unavailable. Check DATABASE_URL and ensure Postgres is running.",
        },
    )

app.include_router(health.router)
app.include_router(api.api_router)
