"""FastAPI application entrypoint, router registration, lifespan, and security headers."""

import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.air_quality.router import router as air_quality_router
from app.alerts.router import router as alerts_router
from app.assistant.router import router as chat_router
from app.auth.router import router as auth_router
from app.calculator.router import router as impact_router
from app.calculator.router import summary_router
from app.community.router import router as community_router
from app.core.config import get_settings, validate_security_config
from app.core.errors import register_exception_handlers
from app.core.http_client import close_shared_http_client, init_shared_http_client
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.demo_reset import demo_router
from app.planner.router import router as plan_router
from app.profile.router import consents_router, profile_router

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str
    service: str
    version: str
    environment: str


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Validate security config and manage shared httpx.AsyncClient lifecycle."""
    cfg = get_settings()
    validate_security_config(cfg)
    active_sources = ["open-meteo-modeled"]
    if cfg.openaq_api_key.strip():
        active_sources.insert(0, "openaq")
    if cfg.waqi_api_token.strip():
        active_sources.insert(-1, "waqi")
    logger.info("air_quality_sources_active", sources=active_sources)
    await init_shared_http_client()
    try:
        yield
    finally:
        await close_shared_http_client()


async def _request_context_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Attach X-Request-ID, structured request timing logs, and security headers."""
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_ctx.set(req_id)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    finally:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            duration_ms=duration_ms,
        )
        request_id_ctx.reset(token)
    response.headers["X-Request-ID"] = req_id
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    )
    return response


def _include_routers(app: FastAPI) -> None:
    """Mount all domain API routers onto the FastAPI app."""
    for r in (
        air_quality_router,
        auth_router,
        consents_router,
        profile_router,
        impact_router,
        summary_router,
        plan_router,
        chat_router,
        alerts_router,
        community_router,
        demo_router,
    ):
        app.include_router(r)


async def _health_check() -> HealthResponse:
    """Return service health and active environment."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
    )


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    _include_routers(app)
    app.middleware("http")(_request_context_middleware)
    app.get("/health", response_model=HealthResponse, tags=["system"])(_health_check)
    return app


app = create_app()
