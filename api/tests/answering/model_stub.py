"""A stub HTTP transport for the Claude SDK, so tests drive the real SDK offline (design decision 16).

A test scripts the responses in order: `Reply` is a successful streamed message, `Failure` an HTTP error,
`CONNECTION_ERROR` a dropped connection. The stub records every request body, and answers an unexpected extra
request with a 400, which the client does not retry, so a test fails at once instead of hanging.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import re
from collections.abc import AsyncIterator, Callable, Sequence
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
    delay_s: float = 0.0  # before the response starts
    pause_after_text_s: float = 0.0  # the stream holds after its text, before the rest


@dataclass(frozen=True)
class Failure:
    status: int
    error_type: str
    error_code: str | None = None
    headers: dict[str, str] = field(default_factory=dict)


BLOCK = re.compile(r'<source-[0-9a-f]+ id="(S\d+)" path="([^"]+)" lines="(\d+)-(\d+)"')
CONNECTION_ERROR = "connection error"
Step = Reply | Failure | str
Script = Step | Callable[[dict[str, Any]], Step]  # a reply may be built from the request it answers


def _event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


def _deltas(text: str) -> list[str]:
    """Splits text the way a stream does: in several pieces, each keeping its spaces."""
    words = text.split(" ")
    return [word + ("" if i == len(words) - 1 else " ") for i, word in enumerate(words)]


def stream_body(reply: Reply, message_id: str) -> bytes:
    head, tail = stream_parts(reply, message_id)
    return head + tail


def stream_parts(reply: Reply, message_id: str) -> tuple[bytes, bytes]:
    """The stream, split after its text, where a scripted pause or a drop happens."""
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
    split = len(events)
    if reply.error_after_text is not None:
        error = {"type": "error", "error": {"type": reply.error_after_text, "message": "scripted"}}
        return "".join(events).encode(), _event("error", error).encode()
    if reply.drop_after_text:
        return "".join(events).encode(), b""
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
    return "".join(events[:split]).encode(), "".join(events[split:]).encode()


async def _dropping(body: bytes) -> AsyncIterator[bytes]:
    yield body
    raise httpx2.ReadError("scripted: the connection dropped mid-body")


async def _paused(head: bytes, tail: bytes, seconds: float, stub: ModelStub) -> AsyncIterator[bytes]:
    yield head
    try:
        await asyncio.sleep(seconds)
    except asyncio.CancelledError:
        stub.cancelled += 1  # the reader went away while the stream was open
        raise
    yield tail


class ModelStub:
    def __init__(self, *script: Script) -> None:
        self._script = list(script)
        self._ids = itertools.count(1)
        self.requests: list[dict[str, Any]] = []
        self.headers: list[httpx2.Headers] = []
        self.cancelled = 0

    def transport(self) -> httpx2.MockTransport:
        return httpx2.MockTransport(self._handle)

    async def _handle(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        self.requests.append(body)
        self.headers.append(request.headers)
        if not self._script:
            return self._error(400, "invalid_request_error", None, {}, "unexpected request in the stub")
        scripted = self._script.pop(0)
        step = scripted(body) if callable(scripted) else scripted
        if step == CONNECTION_ERROR:
            raise httpx2.ConnectError("scripted connection error", request=request)
        if isinstance(step, Failure):
            return self._error(step.status, step.error_type, step.error_code, step.headers, "scripted")
        assert isinstance(step, Reply)
        if step.delay_s:
            await asyncio.sleep(step.delay_s)
        head, tail = stream_parts(step, f"msg_{next(self._ids)}")
        headers = {"content-type": "text/event-stream"}
        if step.drop_after_text:
            return httpx2.Response(200, headers=headers, content=_dropping(head))
        if step.pause_after_text_s:
            return httpx2.Response(
                200, headers=headers, content=_paused(head, tail, step.pause_after_text_s, self)
            )
        return httpx2.Response(200, headers=headers, content=head + tail)

    @staticmethod
    def _error(
        status: int, error_type: str, code: str | None, headers: dict[str, str], message: str
    ) -> httpx2.Response:
        error: dict[str, Any] = {"type": error_type, "message": message}
        if code is not None:
            error["details"] = {"error_code": code}
        return httpx2.Response(status, headers=headers, json={"type": "error", "error": error})


def texts(request: dict[str, Any]) -> str:
    """Every piece of text in a request's messages, joined."""
    pieces: list[str] = []
    for message in request["messages"]:
        content = message["content"]
        for block in [content] if isinstance(content, str) else content:
            if isinstance(block, str):
                pieces.append(block)
            elif block.get("type") == "text":
                pieces.append(block["text"])
            elif block.get("type") == "tool_result":
                pieces.append(
                    block["content"] if isinstance(block["content"], str) else str(block["content"])
                )
    return "\n".join(pieces)


def cite(path: str | None = None, prefix: str = "", **reply: Any) -> Callable[[dict[str, Any]], Reply]:
    """A reply that cites the first line of the first block shown for the path, or of any block."""

    def build(request: dict[str, Any]) -> Reply:
        for handle, shown_path, start, _end in BLOCK.findall(texts(request)):
            if path is None or shown_path == path:
                return Reply(text=f"{prefix}It is here [{handle}:{start}].", **reply)
        raise AssertionError(f"no block for {path} in the request")

    return build
