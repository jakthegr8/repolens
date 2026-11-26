"""Claude Haiku 5.5 judges faithfulness and key facts through a forced tool call (spec: evals).

The judge is called through the real SDK, against scripted responses, with no key and no network.
"""

import asyncio
import json
from typing import Any

import pytest
from model_stub import ModelStub, Reply, ToolCall, texts

from repolens.answering.prompts import PROMPTS, prompt_version
from repolens.answering.tools import definitions
from repolens.evals import judge as judging
from repolens.evals.answers import check, judged
from repolens.evals.golden import GoldenCase
from repolens.evals.judge import Judgment, judge, judge_version
from repolens.llm import Claude

CASE = GoldenCase(
    id="auth-where",
    target="tiny-shop",
    question="Where is the auth token verified?",
    answerable=True,
    expected_files=("app/auth.py",),
    key_facts=("verify_token checks the HMAC signature", "require_user reads the bearer token"),
)
ANSWER: dict[str, Any] = {
    "mode": "agent",
    "outcome": "answered",
    "stop_reason": "end_turn",
    "text": "verify_token checks the signature [1](#cite-1), and require_user calls it [2](#cite-2).",
    "citations": [
        {
            "n": 1,
            "path": "app/auth.py",
            "start_line": 10,
            "end_line": 11,
            "permalink": None,
            "lines": ["def verify_token(token):", "    return hmac.compare_digest(sign(token), token.sig)"],
        },
        {
            "n": 2,
            "path": "app/auth.py",
            "start_line": 30,
            "end_line": 30,
            "permalink": None,
            "lines": ["    user = verify_token(bearer)"],
        },
    ],
    "dropped": [],
}


async def _no_sleep(_seconds: float) -> None:
    return None


def run(*replies: Reply) -> tuple[Judgment | None, ModelStub]:
    stub = ModelStub(*replies)

    async def go() -> Judgment | None:
        claude = Claude("test-key", transport=stub.transport(), sleep=_no_sleep, jitter=lambda: 0.0)
        try:
            found, _usage = await judge(claude, CASE, ANSWER)
            return found
        finally:
            await claude.aclose()

    return asyncio.run(go()), stub


def judgment(**input: Any) -> Reply:
    return Reply(tool_calls=[ToolCall("toolu_judge", "record_judgment", input)], stop_reason="tool_use")


VALID = {
    "faithfulness": 4,
    "unsupported": [],
    "facts": [{"index": 0, "present": True}, {"index": 1, "present": False}],
}


def test_judgment_parsed() -> None:
    found, _ = run(judgment(**VALID))

    assert found is not None
    scored = judged(check(CASE, "agent", [("answer", ANSWER)]), found)
    assert (scored.faithfulness, scored.fact_coverage) == (4, 0.5)


def test_judge_request_shape() -> None:
    _, stub = run(judgment(**VALID))

    (request,) = stub.requests
    assert request["model"] == "claude-haiku-5-5"
    assert request["tool_choice"] == {"type": "tool", "name": "record_judgment"}
    assert [tool["name"] for tool in request["tools"]] == ["record_judgment"]
    assert request["thinking"] == {"type": "disabled"}
    text = texts(request)
    fence = text.split("<materials-")[1].split(">", 1)[0]
    materials = json.loads(text.split(f"<materials-{fence}>")[1].split(f"</materials-{fence}>")[0])
    assert materials["key_facts"] == list(CASE.key_facts)
    assert [cited["text"] for cited in materials["citations"]] == [
        "\n".join(ANSWER["citations"][0]["lines"]),
        "\n".join(ANSWER["citations"][1]["lines"]),
    ]
    assert materials["question"] == CASE.question
    assert materials["answer"] == ANSWER["text"]


@pytest.mark.parametrize(
    "reply",
    [
        Reply(text="I would give it a 4."),
        judgment(**{**VALID, "faithfulness": 7}),
        judgment(**{**VALID, "facts": [{"index": 0, "present": True}]}),  # a key fact left out
        judgment(**{**VALID, "facts": [{"index": 0, "present": True}, {"index": 0, "present": False}]}),
        judgment(**{**VALID, "faithfulness": "4"}),  # a number sent as text
    ],
)
def test_unusable_judgment_is_missing(reply: Reply) -> None:
    found, _ = run(reply)

    assert found is None
    scored = judged(check(CASE, "agent", [("answer", ANSWER)]), found)
    assert (scored.judgment_missing, scored.faithfulness, scored.fact_coverage) == (True, None, None)


def test_judge_version_is_separate(monkeypatch: pytest.MonkeyPatch) -> None:
    answers_before, judge_before = prompt_version(definitions()), judge_version()

    monkeypatch.setattr(judging, "JUDGE_SYSTEM", judging.JUDGE_SYSTEM + " Be strict.")

    assert judge_version() != judge_before
    assert prompt_version(definitions()) == answers_before
    assert all(judging.JUDGE_SYSTEM not in text for text in PROMPTS.values())
