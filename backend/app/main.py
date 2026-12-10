import logging
from contextlib import asynccontextmanager
from threading import BoundedSemaphore
from time import perf_counter
from uuid import uuid4

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg_pool import PoolTimeout

from backend.app.core.auth import Auth
from backend.app.core.config import load_settings
from backend.app.core.rules import event
from backend.app.repositories.postgres import DomainError, Postgres
from backend.app.routers.api import Limit, router
from backend.app.services.analysis import Gemini


def failure(request, status, code, message):
    return JSONResponse(
        {"error": {"code": code, "message": message, "request_id": str(request.state.request_id)}},
        status_code=status,
        headers={"Cache-Control": "no-store", "X-Request-ID": str(request.state.request_id)},
    )


def create_app(settings=None, repo=None, auth=None, ai=None):
    settings = settings or load_settings()
    repo = repo if repo is not None else Postgres(settings)

    @asynccontextmanager
    async def lifespan(_):
        logging.basicConfig(level=settings.log_level, format="%(message)s")
        repo.open()
        event("startup", environment=settings.app_env)
        try:
            yield
        finally:
            repo.close()
            event("shutdown")

    app = FastAPI(title="AURA+", version="0.1.0", lifespan=lifespan,
                  docs_url=None if settings.app_env == "production" else "/docs",
                  redoc_url=None, openapi_url=None if settings.app_env == "production" else "/openapi.json")
    app.state.settings, app.state.repo = settings, repo
    app.state.auth, app.state.ai = auth or Auth(settings), ai or Gemini(settings)
    app.state.limit, app.state.ai_slots = Limit(), BoundedSemaphore(2)

    @app.middleware("http")
    async def safe_request(request: Request, call_next):
        start = perf_counter()
        request.state.request_id = uuid4()
        if request.method in {"POST", "PATCH", "PUT"}:
            length = request.headers.get("content-length")
            if length is None or not length.isdecimal():
                return failure(request, 411, "length_required", "Send a bounded JSON request body.")
            if len(length) > 6 or int(length) > 64_000:
                return failure(request, 413, "request_too_large", "The request body exceeds the size limit.")
        response = await call_next(request)
        response.headers["X-Request-ID"] = str(request.state.request_id)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        route = request.scope.get("route")
        event("http_request", request_id=request.state.request_id, method=request.method,
              route=getattr(route, "path", "unmatched"), status=response.status_code,
              duration_ms=round((perf_counter() - start) * 1000, 1))
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request, error):
        return failure(request, error.status, error.code, error.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return failure(request, 422, "invalid_request", "Check the request fields and their allowed values.")

    @app.exception_handler(psycopg.Error)
    @app.exception_handler(PoolTimeout)
    async def database_error(request, error):
        event("database_error", request_id=request.state.request_id, error_type=type(error).__name__)
        return failure(request, 503, "database_unavailable", "The database operation could not be completed.")

    @app.exception_handler(Exception)
    async def unexpected(request, error):
        event("application_error", request_id=request.state.request_id, error_type=type(error).__name__)
        return failure(request, 500, "internal_error", "The operation could not be completed.")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready():
        try:
            if repo.ready():
                return {"status": "ready"}
        except (DomainError, psycopg.Error, PoolTimeout):
            pass
        return JSONResponse({"status": "unavailable"}, status_code=503)

    app.include_router(router)
    assets = settings.frontend_dir / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(request: Request, path: str):
        if path.startswith(("api/", "assets/")) or path in {"api", "assets", "docs", "openapi.json"}:
            return failure(request, 404, "not_found", "The requested resource was not found.")
        index = settings.frontend_dir / "index.html"
        if not index.is_file():
            return failure(request, 404, "frontend_unbuilt", "Build the React frontend to use the web application.")
        return FileResponse(index, headers={
            "Cache-Control": "no-cache",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                       "script-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
                                       "form-action 'self'; base-uri 'none'",
        })

    return app


app = create_app()
