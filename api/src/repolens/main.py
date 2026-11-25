"""The RepoLens API. Run with `uvicorn --factory repolens.main:create_app`."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Literal

from fastapi import FastAPI, Response
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from pydantic import BaseModel

from repolens.config import Settings
from repolens.db import create_pool, database_ok
from repolens.telemetry import RequestIdMiddleware, build_tracer_provider, configure_logging

VERSION = version("repolens")
logger = logging.getLogger(__name__)


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    db: Literal["ok", "unavailable"]
    version: str


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()
    configure_logging(config.log_level)
    pool = create_pool(config)
    tracer_provider = build_tracer_provider(config, VERSION)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await pool.open(wait=False)
        logger.info(
            "api started",
            extra={"fields": {"version": VERSION, "trace_exporter": config.otel_traces_exporter}},
        )
        yield
        await pool.close()
        tracer_provider.shutdown()

    app = FastAPI(title="RepoLens API", version=VERSION, lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=tracer_provider)

    @app.get("/health")
    async def health(response: Response) -> Health:
        db_ok = await database_ok(pool, config.db_check_timeout_s)
        if not db_ok:
            response.status_code = 503
        return Health(
            status="ok" if db_ok else "degraded", db="ok" if db_ok else "unavailable", version=VERSION
        )

    return app
