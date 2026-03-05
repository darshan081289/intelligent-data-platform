"""
Intelligent Data Analytics Platform - FastAPI Application Entry Point.
"""

import time
from contextlib import asynccontextmanager
from typing import AsyncIterator

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, make_asgi_app

from api.routes import (
    admin,
    analytics,
    auth,
    datasets,
    decision,
    forecast,
    models,
    nlp,
    pipelines,
    predict,
    train,
)
from core.config import settings
from core.database import engine, Base
from core.observability import setup_tracing

logger = structlog.get_logger(__name__)

REQUEST_COUNT = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"]
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request latency", ["method", "endpoint"]
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application lifecycle."""
    logger.info("Starting Intelligent Data Analytics Platform", version=settings.APP_VERSION)
    setup_tracing()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized")
    yield
    logger.info("Shutting down platform")
    await engine.dispose()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Intelligent Data Analytics Platform",
        description="Enterprise AI + ML Decision Intelligence System",
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # Prometheus metrics endpoint
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)

    # Request instrumentation middleware
    @app.middleware("http")
    async def instrument_requests(request: Request, call_next):
        start_time = time.time()
        response = await call_next(request)
        duration = time.time() - start_time
        REQUEST_COUNT.labels(
            method=request.method,
            endpoint=request.url.path,
            status=response.status_code,
        ).inc()
        REQUEST_LATENCY.labels(
            method=request.method,
            endpoint=request.url.path,
        ).observe(duration)
        return response

    # Global exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error("Unhandled exception", exc_info=exc, path=request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "type": type(exc).__name__},
        )

    # Health check
    @app.get("/health", tags=["Health"])
    async def health_check():
        return {"status": "healthy", "version": settings.APP_VERSION}

    @app.get("/ready", tags=["Health"])
    async def readiness_check():
        return {"status": "ready"}

    # Register routers
    prefix = "/api/v1"
    app.include_router(auth.router, prefix=f"{prefix}/auth", tags=["Authentication"])
    app.include_router(datasets.router, prefix=f"{prefix}/datasets", tags=["Datasets"])
    app.include_router(pipelines.router, prefix=f"{prefix}/pipelines", tags=["Pipelines"])
    app.include_router(models.router, prefix=f"{prefix}/models", tags=["Models"])
    app.include_router(train.router, prefix=f"{prefix}/train", tags=["Training"])
    app.include_router(predict.router, prefix=f"{prefix}/predict", tags=["Predictions"])
    app.include_router(forecast.router, prefix=f"{prefix}/forecast", tags=["Forecasting"])
    app.include_router(analytics.router, prefix=f"{prefix}/analytics", tags=["Analytics"])
    app.include_router(decision.router, prefix=f"{prefix}/decision", tags=["Decision Engine"])
    app.include_router(nlp.router, prefix=f"{prefix}/nlp", tags=["NLP"])
    app.include_router(admin.router, prefix=f"{prefix}/admin", tags=["Admin"])

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        workers=settings.API_WORKERS,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
