"""FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app import __version__
from app.api.routers import (
    accounts,
    ai,
    approvals,
    auth,
    dashboard,
    recommendations,
    reports,
    resources,
    system,
)
from app.core.config import settings
from app.db.session import SessionLocal, engine, init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.demo_mode:
        from app.seed import seed_demo_data

        db = SessionLocal()
        try:
            created = seed_demo_data(db, with_scan=False)
            if created:
                logger.info("Seeded demo users and account")
        except Exception as exc:  # noqa: BLE001 - never block startup
            logger.warning("Demo seed skipped: %s", exc)
        finally:
            db.close()
    logger.info("API ready (demo_mode=%s, llm=%s)", settings.demo_mode, settings.llm_enabled)
    yield


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description=(
        "Cloud cost optimization with deterministic waste detection, "
        "AI explanations and an admin approval gate before any change."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # Bearer tokens in the Authorization header, not cookies.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    auth.router,
    accounts.router,
    resources.router,
    dashboard.router,
    recommendations.router,
    approvals.router,
    reports.router,
    ai.router,
    system.router,
):
    app.include_router(router, prefix=settings.api_prefix)


@app.get("/health", tags=["system"])
def health() -> dict:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database = "ok"
    except Exception as exc:  # noqa: BLE001
        database = f"error: {exc.__class__.__name__}"
    return {
        "status": "ok" if database == "ok" else "degraded",
        "version": __version__,
        "database": database,
        "demo_mode": settings.demo_mode,
    }


@app.get("/", tags=["system"])
def root() -> dict:
    return {
        "name": settings.app_name,
        "version": __version__,
        "docs": "/docs",
        "api": settings.api_prefix,
    }
