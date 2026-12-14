from __future__ import annotations

from contextlib import asynccontextmanager
import os
import platform
from fastapi import FastAPI, Request, Response

from app.core.config import settings
from app.core.database import init_db
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.docker.router import router as docker_router
from app.modules.files.router import router as files_router
from app.modules.monitoring.router import router as monitoring_router
from app.modules.network.router import router as network_router
from app.modules.packages.router import router as packages_router
from app.modules.processes.router import router as processes_router
from app.modules.services.router import router as services_router
from app.modules.settings.router import router as settings_router
from app.modules.terminal.router import router as terminal_router
from app.modules.terminal.service import terminal_manager
from app.modules.tools.router import router as tools_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(settings.resolved_db_path())
    try:
        yield
    finally:
        terminal_manager.close_all()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url=f"{settings.api_prefix}/docs" if settings.environment != "production" else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next) -> Response:
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get(f"{settings.api_prefix}/health", tags=["system"])
    async def health_check() -> dict[str, object]:
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": settings.app_version,
            "os": platform.system(),
            "pid": os.getpid(),
            "workers_configured": settings.workers,
        }

    app.include_router(auth_router, prefix=settings.api_prefix)
    app.include_router(audit_router, prefix=settings.api_prefix)
    app.include_router(settings_router, prefix=settings.api_prefix)
    app.include_router(monitoring_router, prefix=settings.api_prefix)
    app.include_router(terminal_router, prefix=settings.api_prefix)
    app.include_router(tools_router, prefix=settings.api_prefix)
    app.include_router(files_router, prefix=settings.api_prefix)
    app.include_router(processes_router, prefix=settings.api_prefix)
    app.include_router(services_router, prefix=settings.api_prefix)
    app.include_router(network_router, prefix=settings.api_prefix)
    app.include_router(packages_router, prefix=settings.api_prefix)
    app.include_router(docker_router, prefix=settings.api_prefix)

    return app


app = create_app()
