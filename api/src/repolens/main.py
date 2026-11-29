"""The RepoLens API. Run with `uvicorn --factory repolens.main:create_app`."""

import asyncio
import json
import logging
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Annotated, Literal

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi import Path as PathParam
from fastapi.responses import StreamingResponse
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import TracerProvider as AnyTracerProvider
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from repolens.answering import closeness, ledger
from repolens.answering.graph import Event, Models, Turn, answer, load_repository, search_answer
from repolens.config import Settings
from repolens.db import create_pool, database_ok
from repolens.embeddings import Embedder, EmbeddingFailed, ModelMissing, UnknownModel, load_embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner, SecretScanner
from repolens.ingest.sources import Source, SourceError, parse_source
from repolens.llm import Claude
from repolens.retrieval.search import EmbedderMismatch, NoIndex, SearchRequest, SearchResults, search
from repolens.telemetry import RequestIdMiddleware, build_tracer_provider, configure_logging

VERSION = version("repolens")
logger = logging.getLogger(__name__)


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    db: Literal["ok", "unavailable"]
    answers: Literal["enabled", "no_key"]
    version: str


class Spend(BaseModel):
    month_usd: float  # this calendar month's answers in UTC, estimated at list prices
    limit_usd: float | None


# The ledger's own cost estimates since the start of this calendar month in UTC. A run that called no model,
# or whose cost is unknown, adds nothing.
_MONTH_SPEND = (
    "SELECT coalesce(sum((usage->>'cost_usd')::numeric), 0) FROM answers"
    " WHERE created_at >= date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"
)


class AskTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(max_length=2000)
    answer: str = Field(max_length=20_000)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    history: list[AskTurn] = Field(default_factory=list, max_length=20)
    mode: Literal["agent", "single_shot"] = "agent"

    @field_validator("question")
    @classmethod
    def _readable(cls, question: str) -> str:
        if not question.strip() or "\x00" in question:
            raise ValueError("the question needs words")
        return question


ClaudeFactory = Callable[[str, AnyTracerProvider], Claude]


def _claude(api_key: str, tracer_provider: AnyTracerProvider) -> Claude:
    return Claude(api_key, tracer_provider=tracer_provider)


def _sse(name: str, data: dict[str, object]) -> str:
    return f"event: {name}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"


async def _stream(events: AsyncIterator[Event], request: Request) -> AsyncIterator[str]:
    """The events as server-sent events, ending in `done`. A client that leaves cancels the run, model call
    included. The stream watches for the disconnect, since a server need not report one until it sends."""
    queue: asyncio.Queue[str | None] = asyncio.Queue()

    async def produce() -> None:
        answer_id = None
        try:
            async for name, data in events:
                if name == "recorded":  # the ledger row's id travels in `done`, which ends every stream
                    answer_id = data["answer_id"]
                    continue
                await queue.put(_sse(name, data))
        except Exception as error:  # the stream has started, so the failure travels as an event
            logger.warning("ask failed", extra={"fields": {"error": type(error).__name__}})
            await queue.put(_sse("error", {"code": "internal", "message": "the answer failed"}))
        finally:
            await queue.put(_sse("done", {"answer_id": answer_id}))
            await queue.put(None)

    producer = asyncio.create_task(produce())

    async def watch() -> None:
        while not producer.done():
            if await request.is_disconnected():
                producer.cancel()
                return
            await asyncio.sleep(0.2)

    watcher = asyncio.create_task(watch())
    try:
        while (item := await queue.get()) is not None:
            yield item
    finally:
        producer.cancel()
        watcher.cancel()
        await asyncio.gather(producer, watcher, return_exceptions=True)  # so their cleanup finishes here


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
                self._embedder = load_embedder(self._settings.embedder, api_key=self._settings.voyage_api_key)
            return self._embedder


def create_app(
    settings: Settings | None = None,
    *,
    embedder: Embedder | None = None,
    scanner: SecretScanner | None = None,
    tracer_provider: TracerProvider | None = None,
    claude_factory: ClaudeFactory | None = None,
    ask_slots: int = 3,
) -> FastAPI:
    config = settings if settings is not None else Settings()
    configure_logging(config.log_level)
    pool = create_pool(config)
    provider = tracer_provider or build_tracer_provider(config, VERSION)
    tracer = provider.get_tracer("repolens")
    model = _Model(config, embedder)
    secret_scanner = scanner or GitleaksScanner(config.gitleaks_bin)
    build_claude = claude_factory or _claude
    # Each question holds a pooled connection for its whole run. Capping them leaves the pool's other two
    # connections for /health, search and ingest (design: found while building).
    slots = asyncio.Semaphore(ask_slots)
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
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.allowed_hosts)
    app.add_middleware(RequestIdMiddleware)  # added last, so it wraps the host check and tags its refusals
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)

    @app.get("/health")
    async def health(response: Response) -> Health:
        db_ok = await database_ok(pool, config.db_check_timeout_s)
        if not db_ok:
            response.status_code = 503
        return Health(
            status="ok" if db_ok else "degraded",
            db="ok" if db_ok else "unavailable",
            answers="enabled" if config.anthropic_api_key is not None else "no_key",
            version=VERSION,
        )

    @app.get("/spend")
    async def spend() -> Spend:
        try:
            async with pool.connection(timeout=config.db_check_timeout_s) as conn:
                row = await (await conn.execute(_MONTH_SPEND)).fetchone()
        except (PoolTimeout, psycopg.OperationalError) as unavailable:
            raise HTTPException(503, "the database is unavailable") from unavailable
        return Spend(month_usd=float(row[0]) if row else 0.0, limit_usd=config.spend_limit_usd)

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
        except EmbeddingFailed as failed:
            raise HTTPException(503, str(failed)) from failed
        except (PoolTimeout, psycopg.OperationalError) as unavailable:
            raise HTTPException(503, "the database is unavailable") from unavailable

    @app.get("/answers/{answer_id}")
    async def answer_record(answer_id: Annotated[int, PathParam(ge=1, le=2**63 - 1)]) -> ledger.Record:
        try:
            async with pool.connection(timeout=config.db_check_timeout_s) as conn:
                found = await ledger.read(conn, answer_id)
        except (PoolTimeout, psycopg.OperationalError) as unavailable:
            raise HTTPException(503, "the database is unavailable") from unavailable
        if found is None:
            raise HTTPException(404, f"no answer has the id {answer_id}")
        return found

    @app.get("/answers/{answer_id}/chunks/{position}")
    async def answer_chunk(
        answer_id: Annotated[int, PathParam(ge=1, le=2**63 - 1)],
        position: Annotated[int, PathParam(ge=0, le=10_000)],
    ) -> closeness.ChunkLines:
        """A retrieved chunk's lines, by its place in the answer's record, each with its closeness."""
        try:
            loaded = await asyncio.to_thread(model.get)
        except (ModelMissing, UnknownModel) as unavailable:
            raise HTTPException(503, str(unavailable)) from unavailable
        try:
            async with pool.connection(timeout=config.db_check_timeout_s) as conn:
                found = await ledger.read(conn, answer_id)
                if found is None or position >= len(found.retrieved):
                    raise HTTPException(404, f"answer {answer_id} has no retrieved chunk {position}")
                return await closeness.chunk_lines(conn, loaded, found, found.retrieved[position])
        except closeness.LinesGone as gone:
            raise HTTPException(410, str(gone)) from gone
        except EmbedderMismatch as mismatch:
            raise HTTPException(409, str(mismatch)) from mismatch
        except EmbeddingFailed as failed:
            raise HTTPException(503, str(failed)) from failed
        except (PoolTimeout, psycopg.OperationalError) as unavailable:
            raise HTTPException(503, "the database is unavailable") from unavailable

    @app.post("/ask")
    async def ask(body: AskRequest, request: Request) -> StreamingResponse:
        try:
            loaded = await asyncio.to_thread(model.get)
        except (ModelMissing, UnknownModel) as unavailable:
            raise HTTPException(503, str(unavailable)) from unavailable
        try:
            async with pool.connection(timeout=config.db_check_timeout_s) as conn:
                repository = await load_repository(conn)
        except (PoolTimeout, psycopg.OperationalError) as unavailable:
            raise HTTPException(503, "the database is unavailable") from unavailable
        if repository is None:
            raise HTTPException(404, "no repository is indexed")
        if repository.embedder != loaded.model_id:
            raise HTTPException(
                409,
                f"the index was built with {repository.embedder}, but {loaded.model_id} is configured;"
                " re-ingest to ask",
            )
        if slots.locked():
            raise HTTPException(429, f"{ask_slots} questions are already being answered: ask again shortly")

        async def events() -> AsyncIterator[Event]:
            async with slots, pool.connection() as conn:  # a slot and a connection for the whole run
                if config.anthropic_api_key is None:
                    async for event in search_answer(
                        conn=conn, repository=repository, embedder=loaded, question=body.question
                    ):
                        yield event
                    return
                claude = build_claude(config.anthropic_api_key.get_secret_value(), provider)
                try:
                    async for event in answer(
                        conn=conn,
                        repository=repository,
                        embedder=loaded,
                        claude=claude,
                        question=body.question,
                        history=[Turn(turn.question, turn.answer) for turn in body.history],
                        mode=body.mode,
                        models=Models(answer=config.answer_model, rewrite=config.rewrite_model),
                        tracer_provider=provider,
                        suggest=True,
                    ):
                        yield event
                finally:
                    await claude.aclose()

        return StreamingResponse(
            _stream(events(), request),
            media_type="text/event-stream",
            headers={"cache-control": "no-cache, no-transform"},
        )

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
