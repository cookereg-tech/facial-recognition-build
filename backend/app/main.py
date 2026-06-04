"""FastAPI application factory and entrypoint."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.responses import Response

from app.api.v1 import api_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.middleware import CSRFMiddleware, SecurityHeadersMiddleware
from app.core.rate_limit import limiter
from app.core.scheduler import retention_loop
from app.db.session import session_scope
from app.recognition.engine import engine
from app.services import storage

log = get_logger("crs.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(settings.debug)
    log.info("starting", environment=settings.environment, version="0.1.0")
    try:
        with session_scope() as db:
            engine.reload(db)
    except Exception as exc:  # noqa: BLE001
        log.warning("index_warm_failed", error=str(exc))

    stop = asyncio.Event()
    task: asyncio.Task | None = None
    if settings.environment != "test":
        task = asyncio.create_task(retention_loop(stop))

    yield

    stop.set()
    if task is not None:
        task.cancel()
    log.info("shutting_down")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.project_name,
        version="0.1.0",
        description=(
            "Educational consent-based customer recognition system. "
            "See PRIVACY.md - not for deployment against non-consenting people."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    storage.MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    app.mount("/media", StaticFiles(directory=str(storage.MEDIA_ROOT)), name="media")

    @app.get("/health", tags=["system"])
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "index_size": engine.index.size,
            "index_backend": engine.index.backend,
        }

    @app.get("/metrics", tags=["system"])
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/", include_in_schema=False)
    def root() -> PlainTextResponse:
        return PlainTextResponse("CRS API. See /docs. Educational use only - see PRIVACY.md.")

    return app


app = create_app()
