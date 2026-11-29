"""The Claude client: streaming, RepoLens's retry policy, typed outcomes, usage and cost (spec: answering)."""

import asyncio
import logging
from typing import Any

import pytest
from model_stub import CONNECTION_ERROR, Failure, ModelStub, Reply, Script, ToolCall

from repolens import llm
from repolens.llm import PRICES, Claude, Outcome, Price, Usage, cost_of, price_for

SYSTEM = [{"type": "text", "text": "You answer questions."}]
QUESTION = [{"role": "user", "content": "How are passwords hashed?"}]


class Sleeps:
    """An injected sleep that records the delays it was asked for and returns at once."""

    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def claude(stub: ModelStub, sleeps: Sleeps | None = None, clock: Clock | None = None) -> Claude:
    return Claude(
        "test-key",
        transport=stub.transport(),
        sleep=sleeps if sleeps is not None else Sleeps(),
        jitter=lambda: 0.0,
        clock=clock if clock is not None else Clock(),
    )


def call(client: Claude, **options: Any) -> Outcome:
    return asyncio.run(
        client.call(model="claude-sonnet-5-5", max_tokens=1000, system=SYSTEM, messages=QUESTION, **options)
    )


def test_text_is_forwarded_and_the_request_is_shaped() -> None:
    stub = ModelStub(Reply(text="Passwords are hashed with scrypt."))
    pieces: list[str] = []

    outcome = call(
        claude(stub),
        on_text=pieces.append,
        tools=[{"name": "search_code", "description": "Search.", "input_schema": {"type": "object"}}],
        tool_choice={"type": "auto"},
        effort="medium",
    )

    assert outcome.status == "completed"
    assert outcome.text == "Passwords are hashed with scrypt."
    assert "".join(pieces) == outcome.text
    assert len(pieces) > 1  # forwarded as it streamed, not at the end
    request = stub.requests[0]
    assert request["model"] == "claude-sonnet-5-5"
    assert request["stream"] is True
    assert request["system"] == SYSTEM
    assert request["messages"] == QUESTION
    assert request["cache_control"] == {"type": "ephemeral"}  # the automatic breakpoint (design decision 4)
    assert request["output_config"] == {"effort": "medium"}
    assert request["tool_choice"] == {"type": "auto"}
    assert stub.headers[0]["authorization"] == "Bearer test-key"  # how SDK 2.x sends the key
    assert stub.headers[0]["x-stainless-retry-count"] == "0"


@pytest.mark.parametrize(
    "first",
    [
        Failure(408, "timeout_error"),
        Failure(429, "rate_limit_error"),
        Failure(500, "api_error"),
        Failure(503, "api_error"),
        Failure(529, "overloaded_error"),
        CONNECTION_ERROR,
    ],
    ids=["408", "429", "500", "503", "529", "connection"],
)
def test_transient_failures_are_retried(first: Script) -> None:
    stub, sleeps = ModelStub(first, Reply(text="Done.")), Sleeps()

    outcome = call(claude(stub, sleeps))

    assert outcome.status == "completed"
    assert outcome.attempts == 2
    assert sleeps.calls == [1.0]


def test_attempts_are_capped_at_three() -> None:
    stub, sleeps = ModelStub(*[Failure(503, "api_error")] * 3), Sleeps()

    outcome = call(claude(stub, sleeps))

    assert outcome.status == "failed"
    assert outcome.failure == "upstream"
    assert outcome.attempts == 3
    assert len(stub.requests) == 3
    assert sleeps.calls == [1.0, 2.0]


def test_midstream_overload_retried() -> None:
    stub = ModelStub(
        Reply(text="Passwords are", error_after_text="overloaded_error"),
        Reply(text="Passwords are hashed.", input_tokens=120),
    )
    events: list[str] = []

    outcome = call(
        claude(stub),
        on_text=lambda text: events.append(f"text:{text}"),
        on_retry=lambda attempt, reason, reset: events.append(f"retry:{attempt}:{reset}"),
    )

    assert outcome.status == "completed"
    assert outcome.text == "Passwords are hashed."
    assert events.count("retry:1:True") == 1  # one retry, after text was forwarded, so the caller resets
    assert events.index("retry:1:True") < len(events) - 1
    assert outcome.usage.input_tokens == 100 + 120  # what both attempts reported


def test_dropped_stream_retried() -> None:
    stub = ModelStub(Reply(text="Passwords are", drop_after_text=True), Reply(text="Passwords are hashed."))
    retries: list[str] = []

    outcome = call(claude(stub), on_retry=lambda attempt, reason, reset: retries.append(reason))

    assert outcome.status == "completed"
    assert outcome.text == "Passwords are hashed."
    assert retries == ["ReadError"]  # a mid-body drop is a connection error, so it is retried


def test_no_attempt_when_the_deadline_has_passed() -> None:
    clock, stub = Clock(), ModelStub(Reply())

    outcome = call(claude(stub, clock=clock), deadline=clock.now - 1)

    assert outcome.status == "failed"
    assert outcome.attempts == 0
    assert stub.requests == []


def test_retry_after_honoured() -> None:
    stub, sleeps = (
        ModelStub(Failure(429, "rate_limit_error", headers={"retry-after": "2"}), Reply()),
        Sleeps(),
    )

    outcome = call(claude(stub, sleeps))

    assert outcome.status == "completed"
    assert sleeps.calls == [2.0]


def test_long_retry_after_not_waited() -> None:
    stub, sleeps = ModelStub(Failure(429, "rate_limit_error", headers={"retry-after": "30"})), Sleeps()

    outcome = call(claude(stub, sleeps))

    assert outcome.status == "failed"
    assert outcome.failure == "upstream"
    assert outcome.attempts == 1
    assert "30" in outcome.detail
    assert sleeps.calls == []


def test_spend_limit_not_retried() -> None:
    stub = ModelStub(Failure(429, "rate_limit_error", error_code="enforced_spend_limit_reached"))

    outcome = call(claude(stub))

    assert outcome.status == "failed"
    assert outcome.failure == "spend_limit"
    assert len(stub.requests) == 1


def test_billing_failure_not_retried() -> None:
    stub = ModelStub(Failure(402, "billing_error"))

    outcome = call(claude(stub))

    assert outcome.status == "failed"
    assert outcome.failure == "billing"
    assert len(stub.requests) == 1


def test_auth_failure_not_retried() -> None:
    stub = ModelStub(Failure(401, "authentication_error"))

    outcome = call(claude(stub))

    assert outcome.failure == "auth"
    assert len(stub.requests) == 1


def test_bad_request_not_retried() -> None:
    stub = ModelStub(Failure(400, "invalid_request_error"))

    outcome = call(claude(stub))

    assert outcome.failure == "upstream"
    assert len(stub.requests) == 1


def test_no_attempt_starts_after_the_deadline() -> None:
    clock, sleeps = Clock(), Sleeps()
    stub = ModelStub(Failure(503, "api_error"), Reply())

    outcome = call(claude(stub, sleeps, clock), deadline=clock.now + 0.5)  # the 1 s backoff would cross it

    assert outcome.status == "failed"
    assert outcome.attempts == 1
    assert sleeps.calls == []


def test_refusal_and_truncation_are_typed() -> None:
    stub = ModelStub(Reply(text="", stop_reason="refusal"), Reply(text="A long", stop_reason="max_tokens"))
    client = claude(stub)

    assert call(client).status == "refused"
    assert call(client).status == "truncated"


def test_content_comes_back_as_sent() -> None:
    reply = Reply(
        thinking="Look for the hashing helper.",
        tool_calls=[ToolCall("toolu_1", "search_code", {"query": "hash password"})],
        stop_reason="tool_use",
    )

    outcome = call(claude(ModelStub(reply)))

    thinking, tool_use = outcome.content
    assert thinking["type"] == "thinking"
    assert thinking["thinking"] == "Look for the hashing helper."
    assert thinking["signature"] == "signature-of-msg_1"
    assert tool_use == {
        "type": "tool_use",
        "id": "toolu_1",
        "name": "search_code",
        "input": {"query": "hash password"},
    }
    assert outcome.stop_reason == "tool_use"
    assert outcome.tool_calls == [tool_use]


def test_usage_counts_failed_attempts() -> None:
    stub = ModelStub(*[Reply(text="Partial", error_after_text="api_error")] * 3)

    outcome = call(claude(stub))

    assert outcome.status == "failed"
    assert outcome.usage.input_tokens == 300  # each attempt reported 100 before its stream failed


def test_cost_from_price_table() -> None:
    usage = Usage(input_tokens=1_000, output_tokens=500, cache_read_tokens=10_000, cache_write_tokens=2_000)

    assert cost_of({"claude-sonnet-5-5": usage}) == pytest.approx(0.013)
    assert llm.PRICES_AS_OF == "2026-11-26"


def test_longest_prefix_match(monkeypatch: pytest.MonkeyPatch) -> None:
    assert price_for("claude-sonnet-5-5-20261101") is PRICES["claude-sonnet-5-5"]
    short, long = Price(1, 1, 1, 1), Price(2, 2, 2, 2)
    monkeypatch.setattr(llm, "PRICES", {"claude-x": short, "claude-x-1": long})

    assert price_for("claude-x-1-20261101") is long
    assert price_for("claude-x-2") is short


def test_unknown_model_cost_is_null(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="repolens.llm"):
        cost = cost_of(
            {"claude-sonnet-5-5": Usage(input_tokens=10), "claude-unknown-1": Usage(input_tokens=10)}
        )

    assert cost is None
    assert any(record.levelno == logging.WARNING for record in caplog.records)


def test_sdk_logger_held_at_warning() -> None:
    assert (
        logging.getLogger("anthropic").level == logging.WARNING
    )  # its debug logs would carry request bodies
