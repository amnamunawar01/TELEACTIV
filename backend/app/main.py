"""TeleACTIV FastAPI application entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.pool import close_pool, init_pool
from app.routers import admin, auth, chat, coming_soon, consultations, doctors, notifications
from app.triage.llm_provider import get_llm_provider
from app.triage.ml_model import get_ml_predictor

LOG = logging.getLogger("teleactiv")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.database_url:
        init_pool()
    get_ml_predictor()
    yield
    close_pool()


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="TeleACTIV API",
        description="AI-Powered Symptom Triage & Telemedicine Backend (Module 1)",
        version="2.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(Exception)
    async def safe_exception_handler(_request: Request, exc: Exception):
        # SRS 4.2.2 (11): Error messages must never expose secrets or internal stack details
        LOG.exception("Unhandled error (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected server error occurred. Please try again."},
        )

    @application.get("/api/health")
    def health():
        ml = get_ml_predictor()
        llm = get_llm_provider()
        return {
            "status": "ok",
            "service": "TeleACTIV API",
            "version": "2.0.0",
            "auth_mode": settings.auth_mode,
            "ml_model": {"ready": ml.is_ready, "version": ml.version},
            "llm_provider": {"name": llm.name, "configured": llm.is_configured()},
        }

    application.include_router(auth.router)
    application.include_router(chat.router)
    application.include_router(doctors.router)
    application.include_router(consultations.router)
    application.include_router(notifications.router)
    application.include_router(admin.router)
    application.include_router(coming_soon.router)

    return application


app = create_app()
