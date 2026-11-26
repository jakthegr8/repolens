"""A full answer run: its estimate and cost cap, its partial file and its results (spec: evals).

The runner is driven with scripted answers and judgments, so these tests need no key and no network.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from repolens.evals import retrieval
from repolens.evals.__main__ import main
from repolens.evals.answers import run_answers
from repolens.evals.golden import GoldenCase
from repolens.evals.judge import Fact, Judgment
from repolens.evals.retrieval import EvalError

ANSWERABLE = GoldenCase(
    id="auth-where",
    target="tiny-shop",
    question="Where is the auth token verified?",
    answerable=True,
    expected_files=("app/auth.py",),
    key_facts=("verify_token checks the signature",),
)
UNANSWERABLE = GoldenCase(
    id="payment-provider",
    target="tiny-shop",
    question="Which payment provider does checkout use?",
    answerable=False,
)
CASES = {"tiny-shop": [ANSWERABLE, UNANSWERABLE]}
HEADER: dict[str, Any] = {
    "golden_hash": "a" * 64,
    "versions": {"prompt": "p" * 12, "graph": "g" * 12, "judge": "j" * 12},
    "models": {"answer": "claude-sonnet-5-5", "rewrite": "claude-haiku-5-5", "judge": "claude-haiku-5-5"},
    "measured_on": "2026-11-27",
    "prices_as_of": "2026-11-26",
}


def events(case: GoldenCase, cost: float | None = 0.02) -> list[tuple[str, dict[str, Any]]]:
    cited = [
        {"n": 1, "path": "app/auth.py", "start_line": 1, "end_line": 1, "permalink": None, "lines": ["x"]}
    ]
    answer = {
        "mode": "agent",
        "outcome": "answered" if case.answerable else "not_found",
        "stop_reason": "end_turn",
        "text": "In app/auth.py [1](#cite-1)." if case.answerable else "Not found in this codebase.",
        "citations": cited if case.answerable else [],
        "dropped": [],
    }
    usage: dict[str, Any] = {
        "models": {},
        "cost_usd": cost,
        "latency_ms": 3000,
        "ttft_ms": 800,
        "model_calls": 1,
    }
    return [("answer", answer), ("usage", usage)]


def judge(case: GoldenCase, answer: dict[str, Any]) -> tuple[Judgment | None, float | None]:
    facts = [Fact(index=index, present=True) for index in range(len(case.key_facts))]
    return Judgment(faithfulness=5, unsupported=[], facts=facts), 0.001


def never(*_: object) -> Any:
    raise AssertionError("not reached")


def test_run_refuses_above_cap(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out, partial = tmp_path / "answers.json", tmp_path / "answers.partial.json"

    with pytest.raises(EvalError, match="above the cap"):
        run_answers(
            CASES, index=never, ask=never, judge=never, header=HEADER, out=out, partial=partial, max_usd=0.01
        )

    assert "estimate" in capsys.readouterr().out
    assert not out.exists()
    assert not partial.exists()


def test_run_stops_at_cap(tmp_path: Path) -> None:
    out, partial = tmp_path / "answers.json", tmp_path / "answers.partial.json"
    asked: list[tuple[str, str]] = []

    def ask(case: GoldenCase, mode: str) -> list[tuple[str, dict[str, Any]]]:
        asked.append((case.id, mode))
        return events(case, cost=0.6)

    with pytest.raises(EvalError, match="cap"):
        run_answers(
            CASES,
            index=lambda _target: None,
            ask=ask,
            judge=judge,
            header=HEADER,
            out=out,
            partial=partial,
            max_usd=1.0,
        )

    assert len(asked) == 2  # it stopped before the third question
    assert len(json.loads(partial.read_text())["rows"]) == 2
    assert not out.exists()


def test_run_stops_on_unknown_cost(tmp_path: Path) -> None:
    out, partial = tmp_path / "answers.json", tmp_path / "answers.partial.json"

    with pytest.raises(EvalError, match="cannot be enforced"):
        run_answers(
            CASES,
            index=lambda _target: None,
            ask=lambda case, mode: events(case, cost=None),
            judge=judge,
            header=HEADER,
            out=out,
            partial=partial,
            max_usd=2.0,
        )

    assert not out.exists()
    assert [row["case"] for row in json.loads(partial.read_text())["rows"]] == ["auth-where"]


@pytest.mark.parametrize("failing", ["ask", "judge"])
def test_a_failed_call_keeps_finished_answers(tmp_path: Path, failing: str) -> None:
    out, partial = tmp_path / "answers.json", tmp_path / "answers.partial.json"
    calls: list[str] = []

    def ask(case: GoldenCase, mode: str) -> list[tuple[str, dict[str, Any]]]:
        calls.append("ask")
        if failing == "ask" and len(calls) == 3:
            raise ConnectionError("the network went away")
        return events(case)

    def judging(case: GoldenCase, answer: dict[str, Any]) -> tuple[Judgment | None, float | None]:
        if failing == "judge":
            raise ConnectionError("the network went away")
        return judge(case, answer)

    with pytest.raises(EvalError, match="ConnectionError"):
        run_answers(
            CASES,
            index=lambda _target: None,
            ask=ask,
            judge=judging,
            header=HEADER,
            out=out,
            partial=partial,
            max_usd=2.0,
        )

    kept = json.loads(partial.read_text())["rows"]
    if failing == "ask":
        assert len(kept) == 2  # the two answers paid for before the failure
    else:
        assert [(row["case"], row["judgment_missing"]) for row in kept] == [("auth-where", True)]
    assert not out.exists()


def test_the_last_case_may_pass_the_cap(tmp_path: Path) -> None:
    out, partial = tmp_path / "answers.json", tmp_path / "answers.partial.json"
    only = {"tiny-shop": [ANSWERABLE]}

    results = run_answers(
        only,
        index=lambda _target: None,
        ask=lambda case, mode: events(case, cost=0.6),
        judge=judge,
        header=HEADER,
        out=out,
        partial=partial,
        max_usd=1.0,
    )

    assert results["complete"] is True  # nothing was left to ask, so the finished run is kept
    assert results["spend_usd"] == pytest.approx(1.202)
    assert out.exists()


def test_results_written(tmp_path: Path) -> None:
    out, partial = tmp_path / "answers.json", tmp_path / "answers.partial.json"
    indexed: list[str] = []

    results = run_answers(
        CASES,
        index=indexed.append,
        ask=lambda case, mode: events(case),
        judge=judge,
        header=HEADER,
        out=out,
        partial=partial,
        max_usd=2.0,
    )

    written = json.loads(out.read_text())
    assert written == results
    assert indexed == ["tiny-shop"]
    assert {key: written[key] for key in HEADER} == HEADER
    assert written["complete"] is True
    assert sorted((row["case"], row["mode"]) for row in written["rows"]) == [
        ("auth-where", "agent"),
        ("auth-where", "single_shot"),
        ("payment-provider", "agent"),
        ("payment-provider", "single_shot"),
    ]
    assert written["summary"]["agent"]["answered"] == 1.0
    assert written["summary"]["single_shot"]["refusal"] == 1.0
    assert written["comparisons"]["answered"]["n"] == 1
    assert written["spend_usd"] == pytest.approx(4 * 0.02 + 2 * 0.001)
    assert not partial.exists()


def test_run_needs_key(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(retrieval, "fetch_pinned", never)

    assert main(["answers"]) != 0
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
