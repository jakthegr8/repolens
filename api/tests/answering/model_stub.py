"""A stub HTTP transport for the Claude SDK, so tests drive the real SDK offline (design decision 16).

A test scripts the responses in order: `Reply` is a successful streamed message, `Failure` an HTTP error,
`CONNECTION_ERROR` a dropped connection. The stub records every request body, and answers an unexpected extra
request with a 400, which the client does not retry, so a test fails at once instead of hanging.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx2


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass(frozen=True)
class Reply:
    """One scripted Messages API response, served as a server-sent event stream."""

    text: str = ""
    thinking: str | None = None
    tool_calls: Sequence[ToolCall] = ()
    stop_reason: str = "end_turn"
    model: str = "claude-sonnet-5-5"
    input_tokens: int = 100
    output_tokens: int = 20
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    error_after_text: str | None = None  # an error event type sent after the text, e.g. "overloaded_error"
    drop_after_text: bool = False  # the connection drops after the text, mid-body


@dataclass(frozen=True)
class Failure:
    status: int
    error_type: str
    error_code: str | None = None
    headers: dict[str, str] = field(default_factory=dict)


CONNECTION_ERROR = "connection error"
Script = Reply | Failure | str


def _event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


def _deltas(text: str) -> list[str]:
    """Splits text the way a stream does: in several pieces, each keeping its spaces."""
    words = text.split(" ")
    return [word + ("" if i == len(words) - 1 else " ") for i, word in enumerate(words)]


def stream_body(reply: Reply, message_id: str) -> bytes:
    usage = {
        "input_tokens": reply.input_tokens,
        "output_tokens": 1,
        "cache_creation_input_tokens": reply.cache_write_tokens,
        "cache_read_input_tokens": reply.cache_read_tokens,
    }
    message: dict[str, Any] = {
        "id": message_id,
        "type": "message",
        "role": "assistant",
        "model": reply.model,
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": usage,
    }
    events = [_event("message_start", {"type": "message_start", "message": message})]
    index = itertools.count()

    def block(start: dict[str, Any], deltas: list[dict[str, Any]]) -> None:
        number = next(index)
        events.append(
            _event(
                "content_block_start",
                {"type": "content_block_start", "index": number, "content_block": start},
            )
        )
        for delta in deltas:
            events.append(
                _event(
                    "content_block_delta", {"type": "content_block_delta", "index": number, "delta": delta}
                )
            )
        events.append(_event("content_block_stop", {"type": "content_block_stop", "index": number}))

    if reply.thinking is not None:
        block(
            {"type": "thinking", "thinking": "", "signature": ""},
            [
                {"type": "thinking_delta", "thinking": reply.thinking},
                {"type": "signature_delta", "signature": f"signature-of-{message_id}"},
            ],
        )
    if reply.text:
        block({"type": "text", "text": ""}, [{"type": "text_delta", "text": t} for t in _deltas(reply.text)])
    if reply.error_after_text is not None:
        error = {"type": "error", "error": {"type": reply.error_after_text, "message": "scripted"}}
        return "".join([*events, _event("error", error)]).encode()
    if reply.drop_after_text:
        return "".join(events).encode()
    for call in reply.tool_calls:
        block(
            {"type": "tool_use", "id": call.id, "name": call.name, "input": {}},
            [{"type": "input_json_delta", "partial_json": json.dumps(call.input)}],
        )
    events.append(
        _event(
            "message_delta",
            {
                "type": "message_delta",
                "delta": {"stop_reason": reply.stop_reason, "stop_sequence": None},
                "usage": {"output_tokens": reply.output_tokens},
            },
        )
    )
    events.append(_event("message_stop", {"type": "message_stop"}))
    return "".join(events).encode()


async def _dropping(body: bytes) -> AsyncIterator[bytes]:
    yield body
    raise httpx2.ReadError("scripted: the connection dropped mid-body")


class ModelStub:
    def __init__(self, *script: Script) -> None:
        self._script = list(script)
        self._ids = itertools.count(1)
        self.requests: list[dict[str, Any]] = []
        self.headers: list[httpx2.Headers] = []

    def transport(self) -> httpx2.MockTransport:
        return httpx2.MockTransport(self._handle)

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        self.headers.append(request.headers)
        if not self._script:
            return self._error(400, "invalid_request_error", None, {}, "unexpected request in the stub")
        step = self._script.pop(0)
        if step == CONNECTION_ERROR:
            raise httpx2.ConnectError("scripted connection error", request=request)
        if isinstance(step, Failure):
            return self._error(step.status, step.error_type, step.error_code, step.headers, "scripted")
        assert isinstance(step, Reply)
        body = stream_body(step, f"msg_{next(self._ids)}")
        if step.drop_after_text:
            return httpx2.Response(
                200, headers={"content-type": "text/event-stream"}, content=_dropping(body)
            )
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=body)

    @staticmethod
    def _error(
        status: int, error_type: str, code: str | None, headers: dict[str, str], message: str
    ) -> httpx2.Response:
        error: dict[str, Any] = {"type": error_type, "message": message}
        if code is not None:
            error["details"] = {"error_code": code}
        return httpx2.Response(status, headers=headers, json={"type": "error", "error": error})
