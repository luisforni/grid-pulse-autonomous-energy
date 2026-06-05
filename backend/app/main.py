import asyncio
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.v1 import router as api_v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.mqtt.client import get_mqtt_client

settings = get_settings()
logger = get_logger(__name__)

_mqtt_task: asyncio.Task | None = None  # type: ignore[type-arg]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    global _mqtt_task
    configure_logging(debug=settings.is_development)
    logger.info("gridpulse_starting", env=settings.app_env, version=settings.app_version)

    # Start MQTT listener in background
    mqtt = get_mqtt_client()
    _mqtt_task = asyncio.create_task(mqtt.run())
    logger.info("mqtt_listener_started")

    yield

    if _mqtt_task:
        _mqtt_task.cancel()
        try:
            await _mqtt_task
        except asyncio.CancelledError:
            pass
    logger.info("gridpulse_shutdown")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Decentralized smart grid management platform. "
            "Autonomous AI agents buy, sell, and store energy in real-time."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.is_development else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_v1_router, prefix="/api")

    if settings.metrics_enabled:
        Instrumentator().instrument(app).expose(app, endpoint="/metrics")

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": settings.app_version}

    return app


app = create_app()
