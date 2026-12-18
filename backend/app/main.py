"""FastAPI app factory. `uvicorn app.main:app`. Routers are registered by app.routes.* (added per phase)."""
from __future__ import annotations

import os
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import logger
from .cache import CacheService
from .config import Config, load_config, validate
from .errors import ApiError, send_error
from .security import Guard
from .ttl import make_ttl

START = time.time()


class Deps:
    """Everything the routes need; tests replace the provider and the LLM chain with fakes."""

    def __init__(self, cfg: Config, **kw):
        self.cfg = cfg
        self.cache = kw.get("cache") or CacheService()
        self.ttl = make_ttl(cfg.cache_ttl_multiplier)
        for k, v in kw.items():
            setattr(self, k, v)


def _lifespan(cfg: Config, deps):
    """Optional Postgres pool for the embeddings table (DATABASE_URL). Any failure => memory-only vectors, logged once."""
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def lifespan(app):
        pool = None
        store = getattr(getattr(deps, "embedder", None), "store", None)
        if cfg.database_url and store is not None:
            try:
                import asyncpg
                pool = await asyncpg.create_pool(cfg.database_url, min_size=0, max_size=2, timeout=10)
                store.pool = pool
                deps.db = pool
            except Exception as e:
                logger.warn("db.unavailable", reason=type(e).__name__, fallback="memory")
        try:
            yield
        finally:
            if pool is not None:
                await pool.close()
    return lifespan


def create_app(cfg: Config | None = None, deps: Deps | None = None, rate_limits: dict | None = None, register=None) -> FastAPI:
    cfg = cfg or load_config()
    if deps is None:
        from .services.wiring import Services
        deps = Services(cfg)
    app = FastAPI(lifespan=_lifespan(cfg, deps), title="VERACITY backend (Python)", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.deps = deps

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok", "uptimeSec": round(time.time() - START), "env": cfg.env}

    @app.get("/")
    async def root():
        return {"success": True, "message": "Veracity backend is running", "database": "Connected" if getattr(deps, "db", None) else "Disconnected"}

    @app.get("/api/cache")
    async def cache_stats():
        return {"success": True, "cache": deps.cache.get_stats()}

    if register:
        register(app, deps)
    else:
        from .routes import register_all
        register_all(app, deps)

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError):
        return exc.response()

    @app.exception_handler(StarletteHTTPException)
    async def _http_exc(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return JSONResponse({"success": False, "code": "NOT_FOUND", "message": "Route not found"}, status_code=404)
        if exc.status_code == 405:
            return JSONResponse({"success": False, "code": "NOT_FOUND", "message": "Route not found"}, status_code=404)
        return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": str(exc.detail)}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        return JSONResponse({"success": False, "code": "BAD_REQUEST", "message": "Invalid request"}, status_code=400)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        logger.error("unhandled", error=exc, path=request.url.path)
        return send_error(exc) if getattr(exc, "code", None) else JSONResponse(
            {"success": False, "code": "INTERNAL", "message": "Internal error"}, status_code=500)

    app.add_middleware(Guard, cors_origins=cfg.cors_origins, rate_limits=rate_limits)
    return app


def build_default_app() -> FastAPI:
    cfg = validate(load_config())
    return create_app(cfg)


app = build_default_app() if os.environ.get("VERACITY_NO_AUTOLOAD") != "1" else None
