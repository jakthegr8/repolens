"""The RepoLens API. Run with `uvicorn --factory repolens.main:create_app`."""

import asyncio
import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Response
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, Field

from repolens.config import Settings
from repolens.db import create_pool, database_ok
from repolens.embeddings import Embedder, ModelMissing, UnknownModel, load_embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner, SecretScanner
from repolens.ingest.sources import Source, SourceError, parse_source
from repolens.retrieval.search import EmbedderMismatch, NoIndex, SearchRequest, SearchResults, search
from repolens.telemetry import RequestIdMiddleware, build_tracer_provider, configure_logging

VERSION = version("repolens")
logger = logging.getLogger(__name__)


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    db: Literal["ok", "unavailable"]
    version: str


class IngestRequest(BaseModel):
    source: str = Field(min_length=1, max_length=2048, description="a GitHub URL or a folder under the root")


class IngestStarted(BaseModel):
    id: int
    status: Literal["indexing"]


class _Model:
    """The embedding model, loaded on first use, so the API starts and reports health without it."""

    def __init__(self, settings: Settings, embedder: Embedder | None) -> None:
        self._settings = settings
        self._embedder = embedder
        self._lock = threading.Lock()

    @property
    def model_id(self) -> str:
        return self._embedder.model_id if self._embedder else self._settings.embedder

    def get(self) -> Embedder:
        with self._lock:
            if self._embedder is None:
                self._embedder = load_embedder(self._settings.embedder)
            return self._embedder


def create_app(
    settings: Settings | None = None,
    *,
    embedder: Embedder | None = None,
    scanner: SecretScanner | None = None,
    tracer_provider: TracerProvider | None = None,
) -> FastAPI:
    config = settings if settings is not None else Settings()
    configure_logging(config.log_level)
    pool = create_pool(config)
    provider = tracer_provider or build_tracer_provider(config, VERSION)
    tracer = provider.get_tracer("repolens")
    model = _Model(config, embedder)
    secret_scanner = scanner or GitleaksScanner(config.gitleaks_bin)
    running: set[asyncio.Task[None]] = set()  # strong references, so a running ingest is not collected

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await pool.open(wait=False)
        await asyncio.to_thread(_recover_interrupted, config)
        logger.info(
            "api started",
            extra={"fields": {"version": VERSION, "trace_exporter": config.otel_traces_exporter}},
        )
        yield
        await pool.close()
        provider.shutdown()

    app = FastAPI(title="RepoLens API", version=VERSION, lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)

    @app.get("/health")
    async def health(response: Response) -> Health:
        db_ok = await database_ok(pool, config.db_check_timeout_s)
        if not db_ok:
            response.status_code = 503
        return Health(
            status="ok" if db_ok else "degraded", db="ok" if db_ok else "unavailable", version=VERSION
        )

    @app.post("/repos", status_code=202)
    async def start_ingest(request: IngestRequest) -> IngestStarted:
        try:
            source = parse_source(request.source, config.sources_root)
        except SourceError as rejected:
            raise HTTPException(400, str(rejected)) from rejected
        try:
            repo_id = await asyncio.to_thread(_begin, config, source, model.model_id)
        except pipeline.IngestBusy as busy:
            raise HTTPException(409, str(busy)) from busy
        except psycopg.OperationalError as unavailable:
            raise HTTPException(503, "the database is unavailable") from unavailable
        task = asyncio.create_task(asyncio.to_thread(_ingest, repo_id, source))
        running.add(task)
        task.add_done_callback(_finished)
        return IngestStarted(id=repo_id, status="indexing")

    def _ingest(repo_id: int, source: Source) -> None:
        try:
            pipeline.run(config, repo_id, source, embedder=model.get(), scanner=secret_scanner, tracer=tracer)
        # The thread's boundary: an attempt left in `indexing` would block every later ingest.
        except Exception as error:
            reason = pipeline.failure_reason(error, repo_id)
            with psycopg.connect(config.database_url) as conn:
                pipeline.fail(conn, repo_id, reason)

    def _finished(task: asyncio.Task[None]) -> None:
        running.discard(task)
        if not task.cancelled() and (error := task.exception()):
            # Only a failure to record the outcome reaches here, such as the database going away.
            logger.error(
                "ingest ended without a recorded outcome", extra={"fields": {"error": type(error).__name__}}
            )

    @app.get("/repos/current")
    async def current_report() -> pipeline.Report:
        try:
            async with pool.connection(timeout=config.db_check_timeout_s) as conn:
                found = await pipeline.report_async(conn)
        except (PoolTimeout, psycopg.OperationalError) as unavailable:
            raise HTTPException(503, "the database is unavailable") from unavailable
        if found is None:
            raise HTTPException(404, "no repository has been ingested")
        return found

    @app.post("/search")
    async def search_index(request: SearchRequest) -> SearchResults:
        try:
            loaded = await asyncio.to_thread(model.get)
        except (ModelMissing, UnknownModel) as unavailable:
            raise HTTPException(503, str(unavailable)) from unavailable
        try:
            async with pool.connection(timeout=config.db_check_timeout_s) as conn:
                return await search(conn, loaded, request)
        except NoIndex as missing:
            raise HTTPException(404, str(missing)) from missing
        except EmbedderMismatch as mismatch:
            raise HTTPException(409, str(mismatch)) from mismatch
        except (PoolTimeout, psycopg.OperationalError) as unavailable:
            raise HTTPException(503, "the database is unavailable") from unavailable

    return app


def _begin(config: Settings, source: Source, embedder_id: str) -> int:
    with psycopg.connect(config.database_url) as conn:
        return pipeline.begin(conn, source, embedder_id)


def _recover_interrupted(config: Settings) -> None:
    """At startup no ingest of this process is running, so any attempt still in `indexing` was interrupted.
    Best effort: the API must start even while its database is down."""
    try:
        with psycopg.connect(
            config.database_url, connect_timeout=max(1, round(config.db_check_timeout_s))
        ) as conn:
            count = pipeline.mark_interrupted(conn)
    except psycopg.Error as unavailable:
        logger.warning(
            "could not check for interrupted ingests", extra={"fields": {"error": type(unavailable).__name__}}
        )
        return
    if count:
        logger.warning("interrupted ingests marked failed", extra={"fields": {"count": count}})
