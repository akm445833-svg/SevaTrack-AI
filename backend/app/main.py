"""FastAPI application entry point for SevaTrack AI."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routes import (
    admin,
    admin_complaints,
    admin_healthcare,
    admin_notifications,
    admin_sources,
    admin_transport,
    admin_users,
    assistant,
    auth,
    complaints,
    dashboard,
    data,
    facilities,
    geo,
    healthcare,
    ml,
    notifications,
    predictions,
    transport,
)
from app.core.body_limit import RequestBodyLimitMiddleware
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.rate_limit import RateLimitMiddleware
from app.core.validation import validate_environment
from app.database.schema import current_revision
from app.database.session import engine, init_db
from app.ml.model_store import ModelUnavailableError, model_store
from app.services.auth_service import AuthError
from app.services.complaint_service import ComplaintError
from app.services.email_service import provider_status as email_provider_status
from app.services.facility_image_service import FacilityImageError
from app.services.healthcare_service import HealthcareError
from app.services.import_service import ImportRequestError
from app.services.model_registry_service import RegistryError
from app.services.notification_service import NotificationError
from app.services.prediction_service import PredictionError
from app.services.seed import seed_if_empty
from app.services.transport_service import TransportError

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("Starting %s (%s)", settings.app_name, settings.environment)
    report = validate_environment(settings)
    for warning in report.warnings:
        logger.warning("Configuration: %s", warning)
    if report.errors:
        for error in report.errors:
            logger.error("Configuration: %s", error)
        raise RuntimeError(
            "Unsafe production configuration: " + "; ".join(report.errors)
        )
    init_db()
    schema = current_revision()
    if schema["status"] == "current":
        logger.info("Database schema revision: %s", schema["revision"])
    elif schema["status"] == "not_applied":
        logger.warning(
            "Database has no Alembic revision stamped; run the authorised release "
            "migration step (python -m alembic upgrade head) before serving traffic"
        )
    elif schema["status"] == "mismatch":
        logger.error(
            "Database schema revision %s does not match this release (%s); apply the "
            "verified migration step with this exact commit before serving traffic",
            schema["revision"],
            schema["expected"],
        )
    else:
        logger.warning(
            "Database schema revision is unknown to this release: %s",
            schema.get("error") or "alembic_version is unreadable",
        )
    if model_store.is_available():
        summary = model_store.summary() or {}
        logger.info("Prediction models loaded: version=%s", summary.get("version", "unknown"))
    else:
        logger.warning("Prediction models unavailable: %s", model_store.error)
    if settings.seed_on_startup:
        seed_if_empty()
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title="SevaTrack AI API",
    description=(
        "AI-based public facility availability and reliability prediction system. "
        "Facility records carry explicit provenance: synthetic demonstration data, "
        "administrator entries, imported records and citizen reports are kept distinct. "
        "A facility is only shown as verified after an explicit administrator review. "
        "Predictions are model estimates, not live government status."
    ),
    version=settings.version,
    lifespan=lifespan,
    contact={"name": "SevaTrack AI", "email": settings.admin_email},
    license_info={"name": "MIT"},
    docs_url="/docs" if settings.enable_api_docs else None,
    redoc_url="/redoc" if settings.enable_api_docs else None,
    openapi_url="/openapi.json" if settings.enable_api_docs else None,
    openapi_tags=[
        {"name": "Authentication", "description": "JWT registration and login"},
        {"name": "Facilities", "description": "Browse, search and administer facilities"},
        {"name": "Predictions", "description": "Availability, reliability and failure-risk inference"},
        {"name": "Dashboard", "description": "Citizen dashboard and AI analytics aggregates"},
        {
            "name": "Complaints",
            "description": (
                "Authenticated citizens submit facility reports and track only their own "
                "complaints. Attachments are private and streamed only to the owner or an admin."
            ),
        },
        {
            "name": "Administrator",
            "description": (
                "Administrator-only monitoring, bulk import and facility verification endpoints"
            ),
        },
        {"name": "Data", "description": "Data quality and dataset statistics"},
    ],
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestBodyLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # Local dev servers may pick any port when 5173 is occupied. This regex is
    # development-only: production must list the exact deployed origin(s).
    allow_origin_regex=(
        None
        if settings.is_production
        else r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_prefix = settings.api_v1_prefix
app.include_router(auth.router, prefix=api_prefix)
app.include_router(assistant.router, prefix=api_prefix)
app.include_router(facilities.router, prefix=api_prefix)
app.include_router(healthcare.router, prefix=api_prefix)
app.include_router(transport.router, prefix=api_prefix)
app.include_router(geo.router, prefix=api_prefix)
app.include_router(predictions.router, prefix=api_prefix)
app.include_router(dashboard.router, prefix=api_prefix)
app.include_router(complaints.router, prefix=api_prefix)
app.include_router(admin.router, prefix=api_prefix)
app.include_router(admin_sources.router, prefix=api_prefix)
app.include_router(admin_healthcare.router, prefix=api_prefix)
app.include_router(admin_transport.router, prefix=api_prefix)
app.include_router(admin_complaints.router, prefix=api_prefix)
app.include_router(admin_notifications.router, prefix=api_prefix)
app.include_router(admin_users.router, prefix=api_prefix)
app.include_router(data.router, prefix=api_prefix)
app.include_router(ml.router, prefix=api_prefix)
app.include_router(notifications.router, prefix=api_prefix)


@app.exception_handler(AuthError)
async def auth_error_handler(request: Request, exc: AuthError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers,
    )


@app.exception_handler(PredictionError)
async def prediction_error_handler(request: Request, exc: PredictionError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(ModelUnavailableError)
async def model_error_handler(request: Request, exc: ModelUnavailableError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(ImportRequestError)
async def import_error_handler(request: Request, exc: ImportRequestError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(ComplaintError)
async def complaint_error_handler(request: Request, exc: ComplaintError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(FacilityImageError)
async def facility_image_error_handler(request: Request, exc: FacilityImageError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(HealthcareError)
async def healthcare_error_handler(request: Request, exc: HealthcareError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(TransportError)
async def transport_error_handler(request: Request, exc: TransportError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RegistryError)
async def registry_error_handler(request: Request, exc: RegistryError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(NotificationError)
async def notification_error_handler(request: Request, exc: NotificationError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {"loc": list(error.get("loc", [])), "msg": error.get("msg", "Invalid value")}
        for error in exc.errors()
    ]
    first = errors[0]["msg"] if errors else "Invalid request"
    return JSONResponse(status_code=422, content={"detail": first, "errors": errors})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/", tags=["Health"])
def root() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.version,
        "motto": "Track Services. Predict Availability. Improve Reliability.",
        "docs": "/docs" if settings.enable_api_docs else None,
        "health": "/health",
        "disclaimer": (
            "Facility records have mixed provenance and are labelled as synthetic demo, "
            "imported, administrator-entered or citizen-reported data. Only records marked "
            "verified have passed an administrator review. Predictions are model estimates, "
            "not verified live status."
        ),
    }


@app.get("/health", tags=["Health"])
def health() -> dict:
    database_ok = True
    database_error = None
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - connection failures
        database_ok = False
        database_error = str(exc)

    models_available = model_store.is_available()
    models_summary = model_store.summary() or {}
    schema = current_revision()
    status = "healthy" if database_ok and models_available else "degraded"
    payload = {
        "status": status,
        "version": settings.version,
        "environment": settings.environment,
        "database": {
            "status": "connected" if database_ok else "error",
            "error": database_error,
            "schema": schema,
        },
        "models": {
            "status": "loaded" if models_available else "unavailable",
            "version": models_summary.get("version"),
            "error": model_store.error,
        },
        "email": email_provider_status(),
    }
    return payload
