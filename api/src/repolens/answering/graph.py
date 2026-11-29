"""The answer graph: rewrite, retrieve, a budgeted tool loop, validation and one repair (design decision 8).

LangGraph runs the loop (ADR-0004), and every model call goes through `repolens.llm`. Each stop condition is
an edge: the tool budget, the time budget, the prompt budget and a cut-off turn each lead to one final call
with tools disabled, so every run that does not fail ends in an answer with a typed outcome and stop reason.
Within a run the conversation is append-only, so thinking blocks stay valid and the cache stays warm
(decision 3).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import time
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import StreamWriter
from langsmith.run_helpers import tracing_context
from opentelemetry import trace
from opentelemetry.trace import Tracer, TracerProvider
from psycopg import AsyncConnection

from repolens.answering import ledger
from repolens.answering.budgets import Budgets
from repolens.answering.citations import NOT_FOUND, Problem, check, render, repair_message
from repolens.answering.prompts import PROMPTS, fill, prompt_version, version_of
from repolens.answering.sources import Source, Sources, TagCollision, file_lines
from repolens.answering.tools import Tools, definitions
from repolens.embeddings import Embedder, EmbeddingFailed
from repolens.guardrails.flags import show_hidden
from repolens.ingest.sources import GithubSource, permalink
from repolens.llm import PRICES_AS_OF, Claude, Outcome, Usage, cost_of
from repolens.retrieval.search import Hit, SearchRequest, chunks_by_id, search
from repolens.telemetry import current_trace_id

log = logging.getLogger(__name__)

Mode = Literal["agent", "single_shot"]
Event = tuple[str, dict[str, Any]]

REFUSED = "The model declined to answer this question."
_LIMITS = {
    "tool_budget": "its tool budget",
    "time_budget": "its time limit",
    "token_budget": "its prompt budget",
    "max_tokens": "its output limit",
}
_FAILURES = {
    "upstream": "The model's API could not be reached.",
    "auth": "The Anthropic API key was rejected.",
    "spend_limit": "The Anthropic account behind RepoLens has reached its monthly spend limit, so answers are"
    " paused until its owner raises the limit or it resets.",
    "billing": "The Anthropic account behind RepoLens has a billing problem, such as no credit left, so"
    " answers are paused until its owner fixes it in the Anthropic console.",
}


@dataclass(frozen=True)
class Turn:
    question: str
    answer: str


@dataclass(frozen=True)
class Models:
    answer: str = "claude-sonnet-5-5"
    rewrite: str = "claude-haiku-5-5"
    effort: str = "medium"  # design parameter: adaptive thinking at this effort


@dataclass(frozen=True)
class Repository:
    id: int
    provider: str
    owner: str | None
    name: str | None
    revision: str | None
    embedder: str

    def permalink(self, path: str, start: int, end: int) -> str | None:
        if self.provider != "github" or not (self.owner and self.name and self.revision):
            return None
        source = GithubSource(owner=self.owner, name=self.name)
        return permalink(source, revision=self.revision, path=path, start=start, end=end)


async def load_repository(conn: AsyncConnection) -> Repository | None:
    """The ready index, which a question pins when it starts."""
    row = await (
        await conn.execute(
            "SELECT id, provider, owner, name, revision, embedder FROM repos WHERE status = 'ready'"
        )
    ).fetchone()
    return Repository(*row) if row is not None else None


def trim(history: Sequence[Turn], budgets: Budgets) -> list[Turn]:
    """Whole turns, newest first, while they fit the history budget, estimated from their characters."""
    kept: list[Turn] = []
    used = 0
    for turn in reversed(history):
        tokens = -(-(len(turn.question) + len(turn.answer)) // budgets.chars_per_token)
        if used + tokens > budgets.history_tokens:
            break
        kept.append(turn)
        used += tokens
    return kept[::-1]


def _history_text(history: Sequence[Turn]) -> str:
    return "\n\n".join(
        f"Question: {show_hidden(turn.question)}\nAnswer: {show_hidden(turn.answer)}" for turn in history
    )


class State(TypedDict, total=False):
    route: str


@dataclass
class Run:
    """Everything one question needs, passed to every node as the graph's context."""

    conn: AsyncConnection
    repository: Repository
    embedder: Embedder
    claude: Claude
    question: str
    history: list[Turn]
    trimmed: int  # how many turns the request carried before trimming
    mode: Mode
    budgets: Budgets
    models: Models
    sources: Sources
    tools: Tools
    tracer: Tracer
    clock: Callable[[], float]
    started: float
    writer: StreamWriter = field(default=lambda _chunk: None)
    token: Callable[[int], str] = secrets.token_hex  # draws block tags; the suggestion context draws its own
    standalone: str | None = None
    messages: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: int = 0
    final_reason: str | None = None  # set once the next call must be the final pass
    cut_turn: bool = False  # the last turn stopped at max_tokens with tool calls in it
    answer_text: str = ""
    stop_reason: str = "end_turn"
    refused: bool = False
    failure: tuple[str, str] | None = None
    outcome: str | None = None
    repaired: bool = False
    hard_stopped: bool = False
    problems: list[Problem] = field(default_factory=list)
    usage: dict[str, Usage] = field(default_factory=dict)
    model_calls: int = 0
    attempts: int = 0
    first_text_at: float | None = None
    last_prompt_tokens: int = 0
    appended_chars: int = 0
    forwarded: bool = False
    current: list[str] = field(default_factory=list)  # provisional text of the call in flight
    # For the ledger row (m3-quality, design decision 8).
    retrieved: list[dict[str, Any]] = field(default_factory=list)  # the first search's hits
    tool_log: list[dict[str, Any]] = field(default_factory=list)  # every tool call, run or refused
    final: dict[str, Any] | None = None  # the answer event
    error_code: str | None = None

    @property
    def deadline(self) -> float:
        return self.started + self.budgets.hard_stop_s

    def elapsed(self) -> float:
        return self.clock() - self.started

    def emit(self, name: str, data: dict[str, Any] | None = None) -> None:
        self.writer((name, data if data is not None else {}))

    def append(self, message: dict[str, Any]) -> None:
        self.messages.append(message)
        self.appended_chars += len(json.dumps(message["content"]))

    def budget_left(self) -> str | None:
        """Why the next call must be the final pass, or None while every budget holds."""
        if self.tool_calls >= self.budgets.tool_calls:
            return "tool_budget"
        if self.elapsed() >= self.budgets.tool_cutoff_s:
            return "time_budget"
        projected = self.last_prompt_tokens + self.appended_chars // self.budgets.chars_per_token
        if projected >= self.budgets.prompt_tokens:
            return "token_budget"
        return None

    def _on_text(self, text: str) -> None:
        self.first_text_at = self.first_text_at or self.clock()
        self.forwarded = True
        self.current.append(text)
        self.emit("token", {"text": text})

    def _on_retry(self, attempt: int, reason: str, reset: bool) -> None:
        self.emit("step", {"kind": "retry", "attempt": attempt, "reason": reason})
        if reset:
            self.reset()

    def reset(self) -> None:
        if self.forwarded:
            self.emit("reset")
        self.forwarded, self.current = False, []

    async def answer_call(self, tool_choice: dict[str, str] | None) -> Outcome | None:
        """One call to the answering model, or None when the hard stop cut it off."""
        agent = self.mode == "agent"
        return await self._call(
            model=self.models.answer,
            max_tokens=self.budgets.output_tokens,
            system=[
                {"type": "text", "text": PROMPTS["answer_system"], "cache_control": {"type": "ephemeral"}}
            ],
            messages=self.messages,
            tools=definitions() if agent else None,
            tool_choice=tool_choice if agent else None,
            effort=self.models.effort,
            forward=True,
        )

    async def _call(
        self, *, model: str, forward: bool, retry_steps: bool = True, **options: Any
    ) -> Outcome | None:
        """One model call within the run's deadline. Without `retry_steps`, a retry sends no `step` or
        `reset`."""
        self.model_calls += 1
        remaining = self.deadline - self.clock()
        if remaining <= 0:
            self.hard_stopped = True
            return None
        try:
            async with asyncio.timeout(remaining):
                outcome = await self.claude.call(
                    model=model,
                    deadline=self.deadline,
                    usage=self.usage.setdefault(model, Usage()),
                    on_text=self._on_text if forward else None,
                    on_retry=self._on_retry if retry_steps else None,
                    **options,
                )
        except TimeoutError:
            self.hard_stopped = True
            self.attempts += 1
            return None
        self.attempts += outcome.attempts
        if outcome.last is not None and forward:
            self.last_prompt_tokens, self.appended_chars = outcome.last.prompt_tokens, 0
        return outcome


def _context(runtime: Runtime[Run]) -> Run:
    run = runtime.context
    run.writer = runtime.stream_writer
    return run


async def _rewrite(state: State, runtime: Runtime[Run]) -> State:
    run = _context(runtime)
    if run.trimmed != len(run.history):
        run.emit("step", {"kind": "history_trimmed", "kept": len(run.history)})
    if not run.history:
        return {}
    with run.tracer.start_as_current_span("answer.rewrite"):
        run.sources.fix_tag([run.question, _history_text(run.history)])
        request = f"{run.sources.history(_history_text(run.history))}\n\nLatest question: {run.question}"
        outcome = await run._call(
            model=run.models.rewrite,
            forward=False,
            max_tokens=run.budgets.rewrite_output_tokens,
            system=[{"type": "text", "text": PROMPTS["rewrite_system"]}],
            messages=[{"role": "user", "content": request}],
            thinking={"type": "disabled"},
            effort="low",
        )
        rewritten = outcome.text.strip() if outcome is not None and outcome.status == "completed" else ""
        if rewritten and len(rewritten) <= run.budgets.rewrite_chars:
            run.standalone = rewritten
            run.emit("step", {"kind": "rewrite", "question": rewritten})
        else:
            reason = (
                "the rewrite failed"
                if outcome is None or outcome.status != "completed"
                else "unusable rewrite"
            )
            run.emit("step", {"kind": "rewrite_skipped", "reason": reason})
    return {}


async def _retrieve(state: State, runtime: Runtime[Run]) -> State:
    run = _context(runtime)
    with run.tracer.start_as_current_span("answer.retrieve") as span:
        query = run.standalone or run.question
        results = await search(
            run.conn,
            run.embedder,
            SearchRequest(
                q=query[:1000], mode="hybrid", k=run.budgets.prefetch_k
            ),  # search's own query limit
            repo_id=run.repository.id,
        )
        rows = await chunks_by_id(run.conn, run.repository.id, [hit.chunk_id for hit in results.hits])
        hits = {hit.chunk_id: hit for hit in results.hits}
        history = _history_text(run.history)
        run.sources.fix_tag([run.question, history, *(row.text for row in rows), *(row.path for row in rows)])
        blocks = []
        for row in rows:
            source, _ = run.sources.add(
                path=row.path,
                start_line=row.start_line,
                lines=file_lines(row.text),
                flags=row.flags,
                chunk_id=row.chunk_id,
            )
            run.retrieved.append(_retrieved(source, hits[row.chunk_id]))
            blocks.append(run.sources.block(source))
        parts = [fill("preamble", tag=run.sources.tag)]
        if run.history:
            parts.append(run.sources.history(history))
        parts.extend(blocks)
        parts.append(f"Question: {run.question}")
        run.append({"role": "user", "content": [{"type": "text", "text": "\n\n".join(parts)}]})
        span.set_attribute("repolens.hits", len(rows))
        run.emit("step", {"kind": "retrieve", "hits": len(rows)})
    return {}


async def _model(state: State, runtime: Runtime[Run]) -> State:
    run = _context(runtime)
    with run.tracer.start_as_current_span("answer.model"):
        tool_choice: dict[str, str] | None = None
        if run.mode == "agent":
            if run.final_reason is None and (reason := run.budget_left()) is not None:
                run.final_reason = reason
                run.emit("step", {"kind": "final_pass", "reason": reason})
                _add_note(run, PROMPTS["final_pass"])
            tool_choice = {"type": "auto"} if run.final_reason is None else {"type": "none"}
        run.reset()
        outcome = await run.answer_call(tool_choice)
        if outcome is None:  # the hard stop: keep the text that arrived
            run.answer_text, run.stop_reason = "".join(run.current), "time_budget"
            return {"route": "validate"}
        if outcome.status == "failed":
            run.failure = (outcome.failure or "upstream", outcome.detail)
            return {"route": "finish"}
        run.append({"role": "assistant", "content": outcome.content})
        if outcome.status == "refused":
            run.refused, run.stop_reason = True, "refusal"
            return {"route": "finish"}
        if outcome.tool_calls and run.mode == "agent" and run.final_reason is None:
            run.cut_turn = outcome.status == "truncated"
            run.reset()  # text before a tool call is not the answer
            return {"route": "tools"}
        if outcome.tool_calls:  # a tool call despite tool_choice none: a repair would carry it unanswered
            run.repaired = True
        run.answer_text = outcome.text
        truncated = "max_tokens" if outcome.status == "truncated" else "end_turn"
        run.stop_reason = run.final_reason or truncated
        return {"route": "validate"}


def _add_note(run: Run, note: str) -> None:
    """Adds RepoLens's note to the user message about to be sent, or starts one."""
    last = run.messages[-1]
    if last["role"] == "user":
        last["content"].append({"type": "text", "text": note})
        run.appended_chars += len(note)
    else:
        run.append({"role": "user", "content": [{"type": "text", "text": note}]})


async def _tools(state: State, runtime: Runtime[Run]) -> State:
    run = _context(runtime)
    with run.tracer.start_as_current_span("answer.tools"):
        results: list[dict[str, Any]] = []
        for block in run.messages[-1]["content"]:
            if block.get("type") != "tool_use":
                continue
            error: str | None = None
            if run.cut_turn:
                error = "this call was cut off before its input was complete, so it was not run"
            elif run.tool_calls >= run.budgets.tool_calls:
                error = "tool budget used up: answer from what you have read"
            elif run.elapsed() >= run.budgets.tool_cutoff_s:
                error = "time budget used up: answer from what you have read"
            if error is not None:
                run.tool_log.append(_tool_entry(block, is_error=True, result_chars=len(error)))
                results.append(
                    {"type": "tool_result", "tool_use_id": block["id"], "content": error, "is_error": True}
                )
                continue
            run.tool_calls += 1
            with run.tracer.start_as_current_span("answer.tool") as span:
                result = await run.tools.run(block["name"], block.get("input", {}))
                run.tool_log.append(
                    _tool_entry(block, is_error=result.is_error, result_chars=len(result.content))
                )
                span.set_attribute("gen_ai.tool.name", block["name"])
                span.set_attribute("repolens.result_chars", len(result.content))
                span.set_attribute("repolens.error", result.is_error)
            run.emit(
                "step",
                {
                    "kind": "tool",
                    "name": block["name"],
                    "input": block.get("input", {}),
                    "ok": not result.is_error,
                    "handles": list(result.handles),
                },
            )
            entry: dict[str, Any] = {
                "type": "tool_result",
                "tool_use_id": block["id"],
                "content": result.content,
            }
            if result.is_error:
                entry["is_error"] = True
            results.append(entry)
        run.append({"role": "user", "content": results})
        if run.cut_turn:
            run.cut_turn, run.final_reason = False, "max_tokens"
            run.emit("step", {"kind": "final_pass", "reason": "max_tokens"})
            _add_note(run, PROMPTS["final_pass"])
    return {"route": "model"}


async def _validate(state: State, runtime: Runtime[Run]) -> State:
    run = _context(runtime)
    with run.tracer.start_as_current_span("answer.validate"):
        if run.failure is not None or run.refused or run.answer_text.strip() == NOT_FOUND:
            return {"route": "finish"}
        checked = check(run.answer_text, run.sources)
        problems = list(checked.problems)
        if not checked.valid and not problems:
            problems.append(
                Problem(
                    "answer",
                    "the answer cites no source: cite the lines it relies on, or reply with exactly:"
                    f" {NOT_FOUND}",
                )
            )
        if problems and not run.repaired and not run.hard_stopped:
            run.problems = problems
            return {"route": "repair"}
    return {"route": "finish"}


async def _repair(state: State, runtime: Runtime[Run]) -> State:
    run = _context(runtime)
    with run.tracer.start_as_current_span("answer.repair"):
        run.repaired = True
        run.emit("step", {"kind": "repair", "errors": len(run.problems)})
        run.reset()
        run.append({"role": "user", "content": [{"type": "text", "text": repair_message(run.problems)}]})
        outcome = await run.answer_call({"type": "none"})
        if outcome is None:  # cut off by the hard stop: the first answer is complete, the repair is not
            run.stop_reason = "time_budget"
        elif outcome.status in ("completed", "truncated"):
            run.append({"role": "assistant", "content": outcome.content})
            run.answer_text = outcome.text
        else:
            log.info("repair ended without an answer", extra={"fields": {"status": outcome.status}})
    return {"route": "validate"}


async def _finish(state: State, runtime: Runtime[Run]) -> State:
    run = _context(runtime)
    with run.tracer.start_as_current_span("answer.finish"):
        if run.failure is not None:
            code, detail = run.failure
            run.error_code = code
            run.emit("error", {"code": code, "message": _FAILURES.get(code, detail)})
            return {}
        if run.refused:
            text, citations, dropped, outcome = REFUSED, [], [], "refused"
        else:
            rendered = render(run.answer_text, run.sources)
            citations, dropped = rendered.citations, rendered.dropped
            if citations and rendered.text.lstrip().startswith(NOT_FOUND):
                text, outcome = rendered.text, "not_found"  # it says the code does not answer, and cites why
            elif citations:
                text, outcome = rendered.text, "answered"
            elif run.stop_reason in _LIMITS:
                limit = _LIMITS[run.stop_reason]
                text, outcome = (
                    f"No cited answer: the run stopped at {limit} before it could cite the code.",
                    "incomplete",
                )
            else:
                text, outcome = NOT_FOUND, "not_found"
        run.outcome = outcome
        run.final = {
            "mode": run.mode,
            "outcome": outcome,
            "stop_reason": run.stop_reason,
            "text": text,
            "citations": citations,
            "dropped": dropped,
        }
        run.emit("answer", run.final)
    return {}


def _route(state: State) -> str:
    return state.get("route", "finish")


_NODES = {
    "rewrite": _rewrite,
    "retrieve": _retrieve,
    "model": _model,
    "tools": _tools,
    "validate": _validate,
    "repair": _repair,
    "finish": _finish,
}


def _build(**replaced: Any) -> Any:
    """The compiled graph. Tests may replace a node, to make it fail on purpose."""
    builder = StateGraph(State, context_schema=Run)
    for name, node in _NODES.items():
        builder.add_node(name, replaced.get(name, node))
    builder.add_edge(START, "rewrite")
    builder.add_edge("rewrite", "retrieve")
    builder.add_edge("retrieve", "model")
    builder.add_conditional_edges(
        "model", _route, {"tools": "tools", "validate": "validate", "finish": "finish"}
    )
    builder.add_edge("tools", "model")
    builder.add_conditional_edges("validate", _route, {"repair": "repair", "finish": "finish"})
    builder.add_edge("repair", "validate")
    builder.add_edge("finish", END)
    return builder.compile()


GRAPH = _build()
RECURSION_LIMIT = 30  # a second fence behind the budgets


_LIST_MARKER = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")  # a list marker a reply may put before a question
_QUOTES = "\"'" + "".join(map(chr, (0x201C, 0x201D, 0x2018, 0x2019)))  # straight and curly quotes


def usable_suggestions(text: str, *, asked: Sequence[str], budgets: Budgets) -> list[str]:
    """The reply's lines that are clean questions (design decision 4): each ends with "?", fits the length
    limit, holds no link, and repeats neither a question asked nor an earlier line, ignoring case. A question
    shows as plain text, on a button and as the question asked, so Markdown's code backticks are dropped."""
    seen = {question.strip().casefold() for question in asked}
    kept: list[str] = []
    for line in text.splitlines():
        question = _LIST_MARKER.sub("", line).replace("`", "").strip().strip(_QUOTES).strip()
        key = question.casefold()
        if (
            not question.endswith("?")
            or len(question) > budgets.suggestion_chars
            or "://" in question
            or "](" in question  # a Markdown link
            or "www." in key
            or key in seen
        ):
            continue
        seen.add(key)
        kept.append(question)
        if len(kept) == budgets.suggestions:
            break
    return kept


def _suggestion_context(question: str, final: dict[str, Any], budgets: Budgets) -> str:
    """The question, the answer and each cited range, as the suggestion request reads them. Cited lines are
    already shown as in the source blocks; the rest is escaped the same way."""
    parts = [f"Question: {show_hidden(question)}", f"Answer: {show_hidden(final['text'])}"]
    for citation in final["citations"]:
        lines = "\n".join(citation["lines"])
        where = f"{show_hidden(citation['path'])} lines {citation['start_line']}-{citation['end_line']}"
        parts.append(f"Cited: {where}\n{lines}")
    return "\n\n".join(parts)[: budgets.suggestion_context_chars]


async def _suggest(run: Run, final: dict[str, Any]) -> list[str]:
    """Up to `budgets.suggestions` questions to ask next, from one call to the rewrite model that reads the
    question, the answer and its cited lines as fenced data (design decisions 1 to 5). None when the call does
    not complete, so the answer stands as it is."""
    question = run.standalone or run.question
    context = _suggestion_context(question, final, run.budgets)
    with run.tracer.start_as_current_span("answer.suggest") as span:
        fence = Sources(token=run.token)
        outcome: Outcome | None = None
        status = "hard_stop"  # what `_call` returning None means: the run's deadline had passed
        try:
            fence.fix_tag([context])
            async with asyncio.timeout(run.budgets.suggestion_timeout_s):
                outcome = await run._call(
                    model=run.models.rewrite,
                    forward=False,
                    retry_steps=False,  # the answer on screen is final, so no `step` or `reset` may follow it
                    max_tokens=run.budgets.suggestion_output_tokens,
                    system=[{"type": "text", "text": PROMPTS["suggest_system"]}],
                    messages=[{"role": "user", "content": fence.context(context)}],
                    thinking={"type": "disabled"},
                    effort="low",
                )
        except TagCollision:
            status = "tag_collision"
        except TimeoutError:
            status = "timeout"
        if outcome is not None:
            status = outcome.status
        questions = (
            usable_suggestions(outcome.text, asked=[run.question, question], budgets=run.budgets)
            if outcome is not None and outcome.status == "completed"
            else []
        )
        span.set_attribute("repolens.suggestions", len(questions))
        if not questions:
            log.info("no suggestions", extra={"fields": {"status": status}})
        return questions


def graph_version(budgets: Budgets) -> str:
    """A hash of the graph's nodes and edges and the budgets, so a change to either changes the version."""
    drawn = GRAPH.get_graph()
    nodes = sorted(drawn.nodes)
    edges = sorted((edge.source, edge.target, bool(edge.conditional)) for edge in drawn.edges)
    return version_of({"nodes": nodes, "edges": edges, "budgets": asdict(budgets)})


async def answer(
    *,
    conn: AsyncConnection,
    repository: Repository,
    embedder: Embedder,
    claude: Claude,
    question: str,
    history: Sequence[Turn] = (),
    mode: Mode = "agent",
    budgets: Budgets | None = None,
    models: Models | None = None,
    token: Callable[[int], str] = secrets.token_hex,
    clock: Callable[[], float] = time.monotonic,
    tracer_provider: TracerProvider | None = None,
    suggest: bool = False,
) -> AsyncIterator[Event]:
    """Answers one question, yielding the events of the `/ask` stream except `done` (the event contract).
    With `suggest`, a cited answer is followed by the questions to ask next (follow-up-suggestions)."""
    budgets = budgets if budgets is not None else Budgets()
    tracer = trace.get_tracer("repolens.answering", tracer_provider=tracer_provider)
    sources = Sources(token=token, permalink_for=repository.permalink, line_chars=budgets.line_chars)
    run = Run(
        conn=conn,
        repository=repository,
        embedder=embedder,
        claude=claude,
        question=question,
        history=trim(history, budgets),
        trimmed=len(history),
        mode=mode,
        budgets=budgets,
        models=models if models is not None else Models(),
        sources=sources,
        tools=Tools(conn, repo_id=repository.id, embedder=embedder, sources=sources, budgets=budgets),
        tracer=tracer,
        clock=clock,
        started=clock(),
        token=token,
    )
    with tracer.start_as_current_span("answer") as span, tracing_context(enabled=False):
        try:
            async for chunk in GRAPH.astream(
                {"route": ""}, context=run, stream_mode="custom", config={"recursion_limit": RECURSION_LIMIT}
            ):
                yield chunk
        except EmbeddingFailed as error:  # the embedding model's API, during the first search
            span.set_attribute("repolens.error", type(error).__name__)
            log.warning("answer failed", extra={"fields": {"error": type(error).__name__}})
            run.error_code = "upstream"
            yield ("error", {"code": "upstream", "message": _FAILURES["upstream"]})
        except Exception as error:  # an unexpected failure still ends the stream with an error event
            span.set_attribute("repolens.error", type(error).__name__)
            log.warning("answer failed", extra={"fields": {"error": type(error).__name__}})
            run.error_code = "internal"
            yield ("error", {"code": "internal", "message": "the answer failed"})
        if suggest and run.final is not None and run.outcome == "answered" and run.error_code is None:
            try:
                questions = await _suggest(run, run.final)
            # The answer is final and must still be recorded, so a failure here only costs the suggestions.
            except Exception as error:
                log.warning("suggestions failed", extra={"fields": {"error": type(error).__name__}})
                questions = []
            if questions:
                yield ("suggestions", {"questions": questions})
        usage: dict[str, Any] | None = None
        if run.model_calls:
            usage = _usage(run, budgets)
            span.set_attribute("repolens.cost_usd", usage["cost_usd"] or 0.0)
            span.set_attribute("repolens.model_calls", run.model_calls)
            span.set_attribute("repolens.tool_calls", run.tool_calls)
            span.set_attribute("repolens.prompt_version", usage["prompt_version"])
            span.set_attribute("repolens.graph_version", usage["graph_version"])
            span.set_attribute("repolens.stop_reason", run.stop_reason)
            if run.outcome is not None:
                span.set_attribute("repolens.outcome", run.outcome)
            yield ("usage", usage)
        # A run cancelled by its client never gets here, so it writes no row.
        yield ("recorded", {"answer_id": await ledger.record(run.conn, lambda: _row(run, usage))})


def _row(run: Run, usage: dict[str, Any] | None) -> dict[str, Any]:
    final = run.final
    return {
        "trace_id": current_trace_id(),
        "repo_id": run.repository.id,
        "revision": run.repository.revision,
        "question": run.question,
        "history_turns": run.trimmed,
        "rewritten": run.standalone,
        "mode": run.mode,
        "outcome": final["outcome"] if final else "error",
        "stop_reason": final["stop_reason"] if final else None,
        "error": run.error_code,
        "text": final["text"] if final else None,
        "citations": final["citations"] if final else [],
        "dropped": final["dropped"] if final else [],
        "retrieved": run.retrieved,
        "tools": run.tool_log,
        "usage": usage,
    }


def _retrieved(source: Source, hit: Hit) -> dict[str, Any]:
    """One shown search hit, as the ledger keeps it: the block that showed it, and how it ranked."""
    return {
        "handle": source.handle,
        "path": source.path,
        "start_line": source.start_line,
        "end_line": source.end_line,
        "rank": hit.rank,
        "dense_rank": hit.dense_rank,
        "fts_rank": hit.fts_rank,
        "score": hit.score,
        "similarity": hit.similarity,
    }


def _tool_entry(block: dict[str, Any], *, is_error: bool, result_chars: int) -> dict[str, Any]:
    return {
        "name": block["name"],
        "input": block.get("input", {}),
        "is_error": is_error,
        "result_chars": result_chars,
    }


def _usage(run: Run, budgets: Budgets) -> dict[str, Any]:
    now = run.clock()
    return {
        "models": {
            model: {
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cache_read_tokens": usage.cache_read_tokens,
                "cache_write_tokens": usage.cache_write_tokens,
            }
            for model, usage in run.usage.items()
        },
        "cost_usd": cost_of(run.usage),
        "prices_as_of": PRICES_AS_OF,
        "model_calls": run.model_calls,
        "attempts": run.attempts,
        "latency_ms": round((now - run.started) * 1000),
        "ttft_ms": round((run.first_text_at - run.started) * 1000) if run.first_text_at is not None else None,
        "prompt_version": prompt_version(definitions()),
        "graph_version": graph_version(budgets),
        "trace_id": current_trace_id(),
    }


async def search_answer(
    *,
    conn: AsyncConnection,
    repository: Repository,
    embedder: Embedder,
    question: str,
    budgets: Budgets | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> AsyncIterator[Event]:
    """The answer without an API key: the top hybrid results, cited, and a note that answers need a key."""
    budgets = budgets if budgets is not None else Budgets()
    started = clock()
    row: dict[str, Any] = {
        "trace_id": current_trace_id(),
        "repo_id": repository.id,
        "revision": repository.revision,
        "question": question,
        "history_turns": 0,
        "rewritten": None,
        "mode": "search",
        "outcome": "error",
        "stop_reason": None,
        "error": None,
        "text": None,
        "citations": [],
        "dropped": [],
        "retrieved": [],
        "tools": [],
        "usage": None,
    }
    try:
        results = await search(
            conn,
            embedder,
            SearchRequest(q=question[:1000], mode="hybrid", k=budgets.prefetch_k),
            repo_id=repository.id,
        )
        rows = await chunks_by_id(conn, repository.id, [hit.chunk_id for hit in results.hits])
        hits = {hit.chunk_id: hit for hit in results.hits}
        sources = Sources(permalink_for=repository.permalink, line_chars=budgets.line_chars)
        citations, retrieved = [], []
        for number, chunk in enumerate(rows, start=1):
            source, _ = sources.add(
                path=chunk.path, start_line=chunk.start_line, lines=file_lines(chunk.text), flags=chunk.flags
            )
            retrieved.append(_retrieved(source, hits[chunk.chunk_id]))
            citations.append(
                {
                    "n": number,
                    "path": chunk.path,
                    "start_line": source.start_line,
                    "end_line": source.end_line,
                    "permalink": repository.permalink(chunk.path, source.start_line, source.end_line),
                    "lines": list(source.lines),
                }
            )
    # Every failure still ends with an error event and a ledger row, as `answer()`'s do.
    except Exception as error:
        code = "upstream" if isinstance(error, EmbeddingFailed) else "internal"
        log.warning("answer failed", extra={"fields": {"error": type(error).__name__}})
        yield ("error", {"code": code, "message": _FAILURES.get(code, "the answer failed")})
        yield ("recorded", {"answer_id": await ledger.record(conn, lambda: {**row, "error": code})})
        return
    yield ("step", {"kind": "retrieve", "hits": len(rows)})
    references = " ".join(f"[{number}](#cite-{number})" for number in range(1, len(citations) + 1))
    final: dict[str, Any] = {
        "mode": "search",
        "outcome": "search_only",
        "stop_reason": "no_key",
        "text": "Answers need an Anthropic API key. These are the most relevant places in the code: "
        + references,
        "citations": citations,
        "dropped": [],
    }
    yield ("answer", final)
    usage: dict[str, Any] = {
        "models": {},
        "cost_usd": 0.0,
        "prices_as_of": PRICES_AS_OF,
        "model_calls": 0,
        "attempts": 0,
        "latency_ms": round((clock() - started) * 1000),
        "ttft_ms": None,
        "prompt_version": prompt_version(definitions()),
        "graph_version": graph_version(budgets),
        "trace_id": current_trace_id(),
    }
    yield ("usage", usage)
    finished = {
        **row,
        "outcome": final["outcome"],
        "stop_reason": final["stop_reason"],
        "text": final["text"],
        "citations": citations,
        "retrieved": retrieved,
        "usage": usage,
    }
    yield ("recorded", {"answer_id": await ledger.record(conn, lambda: finished)})
