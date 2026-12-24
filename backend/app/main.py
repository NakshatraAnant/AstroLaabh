"""The AstroLaabh Intelligence API."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Response
from sqlalchemy import text

from .api import admin, analysis, analytics, auth, conversations, customer_reports, evaluation, knowledge, meet, uploads
from .core import errors, weblog
from .core.config import PROJECT_ROOT, get_settings
from .core.db import engine, session_scope

log = logging.getLogger("astro.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    st = get_settings()
    log.info("API %s started (%s)", st.app_version, st.environment)
    yield
    engine().dispose()


def create_app() -> FastAPI:
    st = get_settings()
    weblog.setup(PROJECT_ROOT / ".runtime" / "logs", st.log_level, "api")
    public = st.environment != "production"  # the interactive API description is not served in production
    app = FastAPI(title="AstroLaabh Intelligence API", version=st.app_version, lifespan=lifespan, docs_url="/api/docs" if public else None, redoc_url=None, openapi_url="/api/openapi.json" if public else None,
                  description="Customer conversation, consultation quality and approved knowledge services for the AstroLaabh Android app.")
    app.add_middleware(weblog.Guard)
    errors.install(app)
    v1 = APIRouter(prefix="/api/v1")
    for module in (auth, uploads, conversations, analysis, customer_reports, knowledge, analytics, evaluation, meet, admin):
        v1.include_router(module.router)
    app.include_router(v1)

    @app.get("/health", tags=["system"])
    def health() -> dict:
        """The process is running."""
        return {"status": "ok", "service": "astrolaabh-intelligence", "version": st.app_version}

    @app.get("/ready", tags=["system"])
    def ready(response: Response) -> dict:
        """The database answers and has the expected tables."""
        try:
            with session_scope() as s:
                version = s.scalar(text("select version_num from alembic_version"))
            return {"status": "ready", "database": version}
        except Exception:
            log.exception("readiness check failed")
            response.status_code = 503
            return {"status": "not_ready"}

    return app


app = create_app()
