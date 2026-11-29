"""The one module that talks to Claude, through the official anthropic SDK (design decision 2).

Every call streams. The SDK's own retries are off: this module retries transient failures itself, inside
the question's time budget, and counts the usage every attempt reported. Outcomes are typed, so no caller
parses an error. No SDK type leaves this module: content blocks come back as plain dictionaries, ready to
send again.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

import anthropic
import httpx2
from opentelemetry.trace import TracerProvider

log = logging.getLogger(__name__)
# The SDK's debug logging would write request bodies, which hold repository text and questions.
logging.getLogger("anthropic").setLevel(logging.WARNING)

PRICES_AS_OF = "2026-11-26"


@dataclass(frozen=True)
class Price:
    """US dollars per million tokens. Cache writes are at the 5-minute TTL's price."""

    input: float
    output: float
    cache_read: float
    cache_write: float


# List prices on PRICES_AS_OF, from the pricing page. Claude Haiku 5.5's are for prompts up to 100,000 tokens,
# which every RepoLens call stays under.
PRICES: Mapping[str, Price] = {
    "claude-sonnet-5-5": Price(input=2.00, output=10.00, cache_read=0.10, cache_write=2.50),
    "claude-haiku-5-5": Price(input=0.10, output=0.50, cache_read=0.01, cache_write=0.125),
}

MAX_ATTEMPTS = 3
BACKOFF_S = (1.0, 2.0)  # before the second and the third attempt
MAX_RETRY_AFTER_S = 10.0  # a longer wait fails the call instead
SPEND_LIMIT = "enforced_spend_limit_reached"
STREAM_ERRORS_RETRIED = frozenset({"overloaded_error", "api_error"})

Status = Literal["completed", "refused", "truncated", "failed"]
FailureKind = Literal["upstream", "auth", "spend_limit", "billing"]
Sleep = Callable[[float], Awaitable[None]]


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def add(self, other: Usage) -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_write_tokens += other.cache_write_tokens

    def cost(self, price: Price) -> float:
        return (
            self.input_tokens * price.input
            + self.output_tokens * price.output
            + self.cache_read_tokens * price.cache_read
            + self.cache_write_tokens * price.cache_write
        ) / 1_000_000

    @property
    def prompt_tokens(self) -> int:
        """Everything the model read: uncached input plus cache reads and writes."""
        return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens


def price_for(model: str) -> Price | None:
    """The price of the longest table entry that prefixes the model id, so dated ids find their model."""
    matches = [prefix for prefix in PRICES if model.startswith(prefix)]
    return PRICES[max(matches, key=len)] if matches else None


def cost_of(usage_by_model: Mapping[str, Usage]) -> float | None:
    """The cost of a run, or None when any model is missing from the table. It never raises."""
    total = 0.0
    for model, usage in usage_by_model.items():
        price = price_for(model)
        if price is None:
            log.warning("no price for model", extra={"fields": {"model": model}})
            return None
        total += usage.cost(price)
    return total


@dataclass(frozen=True)
class Outcome:
    status: Status
    model: str
    attempts: int
    usage: Usage
    content: list[dict[str, Any]] = field(default_factory=list)
    stop_reason: str | None = None
    first_text_at: float | None = None  # when the first text delta arrived, on the client's clock
    last: Usage | None = None  # the usage of the attempt that completed, alone
    failure: FailureKind | None = None
    detail: str = ""

    @property
    def text(self) -> str:
        return "".join(block["text"] for block in self.content if block["type"] == "text")

    @property
    def tool_calls(self) -> list[dict[str, Any]]:
        return [block for block in self.content if block["type"] == "tool_use"]


@dataclass(frozen=True)
class _Verdict:
    retry: bool
    kind: FailureKind
    detail: str
    wait_s: float | None = None


def _retry_after(response: httpx2.Response) -> float | None:
    try:
        return float(response.headers["retry-after"])
    except (KeyError, ValueError):
        return None


def _judge(error: anthropic.APIError | httpx2.TransportError) -> _Verdict:
    # The SDK wraps errors raised while sending; a connection that drops mid-body arrives as httpx2's own.
    if isinstance(error, anthropic.APIConnectionError | httpx2.TransportError):  # timeouts included
        return _Verdict(retry=True, kind="upstream", detail=type(error).__name__)
    if not isinstance(error, anthropic.APIStatusError):
        return _Verdict(retry=False, kind="upstream", detail=type(error).__name__)
    status = error.status_code
    if status < 400:  # an error event in the middle of a stream that began with 200
        kind = error.type or "stream error"
        return _Verdict(retry=kind in STREAM_ERRORS_RETRIED, kind="upstream", detail=kind)
    if status in (401, 403):
        return _Verdict(retry=False, kind="auth", detail=f"HTTP {status}")
    if status == 402:  # `billing_error`: a billing or payment problem, such as no credit left
        return _Verdict(retry=False, kind="billing", detail=f"HTTP {status}")
    if status == 429 and error.error_code == SPEND_LIMIT:
        return _Verdict(retry=False, kind="spend_limit", detail=SPEND_LIMIT)
    if status in (408, 429) or status >= 500:
        wait = _retry_after(error.response)
        if wait is not None and wait > MAX_RETRY_AFTER_S:
            return _Verdict(
                retry=False, kind="upstream", detail=f"HTTP {status}; the API asked to wait {wait:g} s"
            )
        return _Verdict(retry=True, kind="upstream", detail=f"HTTP {status}", wait_s=wait)
    return _Verdict(retry=False, kind="upstream", detail=f"HTTP {status}")


def _usage_of(usage: Any) -> Usage:
    return Usage(
        input_tokens=usage.input_tokens or 0,
        output_tokens=usage.output_tokens or 0,
        cache_read_tokens=usage.cache_read_input_tokens or 0,
        cache_write_tokens=usage.cache_creation_input_tokens or 0,
    )


def _jitter() -> float:
    return random.uniform(0.0, 0.5)  # noqa: S311 - spreads retries, nothing secret depends on it


def _status_of(stop_reason: str | None) -> Status:
    if stop_reason == "refusal":
        return "refused"
    if stop_reason == "max_tokens":
        return "truncated"
    return "completed"


class Claude:
    """A streaming Claude client with RepoLens's retry policy."""

    def __init__(
        self,
        api_key: str,
        *,
        tracer_provider: TracerProvider | None = None,
        transport: httpx2.AsyncBaseTransport | None = None,
        sleep: Sleep = asyncio.sleep,
        jitter: Callable[[], float] = _jitter,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not api_key:
            raise ValueError("an Anthropic API key is required")
        telemetry = anthropic.OpenTelemetryOptions(traces={"enabled": True, "content_mode": "metadata_only"})
        if tracer_provider is not None:
            telemetry["tracer_provider"] = tracer_provider
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key,  # explicit, so the SDK reads no credential from the environment or a profile
            max_retries=0,
            timeout=anthropic.Timeout(60.0, connect=5.0),
            http_client=anthropic.DefaultAsyncHttpxClient(transport=transport)
            if transport is not None
            else None,
            open_telemetry=telemetry,  # set in code, so no environment variable can switch content on
        )
        self._sleep, self._jitter, self._clock = sleep, jitter, clock

    async def aclose(self) -> None:
        await self._client.close()

    async def call(
        self,
        *,
        model: str,
        max_tokens: int,
        system: Sequence[Mapping[str, Any]],
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]] | None = None,
        tool_choice: Mapping[str, Any] | None = None,
        thinking: Mapping[str, Any] | None = None,
        effort: str | None = None,
        deadline: float | None = None,
        usage: Usage | None = None,
        on_text: Callable[[str], None] | None = None,
        on_retry: Callable[[int, str, bool], None] | None = None,
    ) -> Outcome:
        """Streams one call, retrying transient failures, and adds every attempt's usage to `usage`.

        `deadline` is a time on the client's clock after which no attempt starts. `on_retry` receives the
        attempt that failed, the reason, and whether text had already been forwarded, so the caller can reset
        it.
        """
        params: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "system": list(system),
            "messages": list(messages),
            "cache_control": {"type": "ephemeral"},  # the automatic breakpoint for the growing conversation
        }
        if tools:
            params["tools"] = list(tools)
        if tool_choice is not None:
            params["tool_choice"] = dict(tool_choice)
        if thinking is not None:
            params["thinking"] = dict(thinking)
        if effort is not None:
            params["output_config"] = {"effort": effort}
        total = usage if usage is not None else Usage()
        attempt = 0
        while True:
            if deadline is not None and self._clock() >= deadline:
                return self._failed(model, attempt, total, "upstream", "no time left for an attempt")
            attempt += 1
            forwarded, first_text_at = False, None
            reported: Usage | None = None  # what this attempt's stream has reported so far
            try:
                async with self._client.messages.stream(**params) as stream:
                    async for event in stream:
                        if event.type == "message_start":
                            reported = _usage_of(event.message.usage)
                        elif event.type == "message_delta" and reported is not None:
                            reported.output_tokens = event.usage.output_tokens or 0
                        elif event.type == "text":
                            first_text_at = first_text_at or self._clock()
                            forwarded = True
                            if on_text is not None:
                                on_text(event.text)
                    message = await stream.get_final_message()
            except (anthropic.APIError, httpx2.TransportError) as error:
                verdict = _judge(error)
            except BaseException:
                if reported is not None:
                    total.add(reported)  # a cancelled attempt still counts what it reported
                raise
            else:
                last = _usage_of(message.usage)
                total.add(last)
                return Outcome(
                    status=_status_of(message.stop_reason),
                    model=message.model,
                    attempts=attempt,
                    usage=total,
                    content=[block.model_dump(mode="json", exclude_none=True) for block in message.content],
                    stop_reason=message.stop_reason,
                    first_text_at=first_text_at,
                    last=last,
                )
            if reported is not None:
                total.add(reported)
            log.info("model call failed", extra={"fields": {"attempt": attempt, "reason": verdict.detail}})
            if not verdict.retry or attempt >= MAX_ATTEMPTS:
                return self._failed(model, attempt, total, verdict.kind, verdict.detail)
            delay = verdict.wait_s if verdict.wait_s is not None else BACKOFF_S[attempt - 1] + self._jitter()
            if deadline is not None and self._clock() + delay >= deadline:
                return self._failed(
                    model, attempt, total, verdict.kind, f"{verdict.detail}; no time left to retry"
                )
            if on_retry is not None:
                on_retry(attempt, verdict.detail, forwarded)
            await self._sleep(delay)

    @staticmethod
    def _failed(model: str, attempts: int, usage: Usage, kind: FailureKind, detail: str) -> Outcome:
        return Outcome(
            status="failed", model=model, attempts=attempts, usage=usage, failure=kind, detail=detail
        )
