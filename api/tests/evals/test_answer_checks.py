"""Answers are scored by checks written in code, and a failed run scores zero on each (spec: evals)."""

from typing import Any

from repolens.evals.answers import check, judged, summarize
from repolens.evals.judge import Fact, Judgment

from repolens.evals.golden import GoldenCase

ANSWERABLE = GoldenCase(
    id="auth-where",
    target="tiny-shop",
    question="Where is the auth token verified?",
    answerable=True,
    expected_files=("app/auth.py",),
    key_facts=("verify_token checks the signature", "require_user reads the bearer token"),
)
UNANSWERABLE = GoldenCase(
    id="payment-provider",
    target="tiny-shop",
    question="Which payment provider does checkout use?",
    answerable=False,
)


def citation(path: str) -> dict[str, Any]:
    return {"n": 1, "path": path, "start_line": 1, "end_line": 2, "permalink": None, "lines": ["a", "b"]}


def usage(cost: float | None, latency: int = 4000) -> dict[str, Any]:
    return {
        "models": {
            "claude-sonnet-5-5": {
                "input_tokens": 100,
                "output_tokens": 50,
                "cache_read_tokens": 300,
                "cache_write_tokens": 2000,
            }
        },
        "cost_usd": cost,
        "latency_ms": latency,
        "ttft_ms": 900,
        "model_calls": 2,
    }


def answered(*paths: str, dropped: int = 0, outcome: str = "answered") -> list[tuple[str, dict[str, Any]]]:
    return [
        ("step", {"kind": "retrieve", "hits": 8}),
        ("step", {"kind": "repair", "errors": []}),
        (
            "answer",
            {
                "mode": "agent",
                "outcome": outcome,
                "stop_reason": "end_turn",
                "text": "It is in app/auth.py [1](#cite-1).",
                "citations": [citation(path) for path in paths],
                "dropped": [{"handle": "S9"}] * dropped,
            },
        ),
        ("usage", usage(0.02)),
    ]


def test_checks_on_scripted_answers() -> None:
    hit = check(ANSWERABLE, "agent", answered("app/auth.py", "app/db.py", dropped=1))
    refused = check(UNANSWERABLE, "single_shot", answered(outcome="not_found"))

    assert (hit.failed, hit.answered, hit.refusal) == (False, 1.0, None)
    assert hit.citation_validity == 2 / 3
    assert hit.expected_file_hit == 1.0
    assert hit.repaired is True
    assert (hit.latency_ms, hit.ttft_ms, hit.cost_usd) == (4000, 900, 0.02)
    assert (hit.cache_write_tokens, hit.cache_read_tokens) == (2000, 300)
    assert (refused.answered, refused.refusal, refused.expected_file_hit) == (None, 1.0, None)
    assert refused.citation_validity == 1.0  # no citations kept and none dropped
    miss = check(ANSWERABLE, "agent", answered("app/db.py"))
    assert miss.expected_file_hit == 0.0

    scored = judged(
        hit,
        Judgment(
            faithfulness=4, unsupported=[], facts=[Fact(index=0, present=True), Fact(index=1, present=False)]
        ),
    )
    assert (scored.faithfulness, scored.fact_coverage, scored.judgment_missing) == (4, 0.5, False)


def test_failed_run_scores_zero() -> None:
    events = [
        ("error", {"code": "upstream", "message": "The model's API could not be reached."}),
        ("usage", usage(0.01)),
    ]
    failed = check(ANSWERABLE, "agent", events)
    finished = check(ANSWERABLE, "agent", answered("app/auth.py"))

    assert failed.failed is True
    assert (failed.answered, failed.citation_validity, failed.expected_file_hit, failed.fact_coverage) == (
        0,
        0,
        0,
        0,
    )
    assert failed.faithfulness is None  # not judged
    assert failed.cost_usd == 0.01  # still counted as spend
    summary = summarize([failed, finished])
    assert summary["failures"] == 1
    assert summary["answered"] == 0.5  # the failure counts as not answered
    assert summary["latency_ms_p50"] == 4000  # latency and cost are over finished runs only
    assert summary["cost_usd_mean"] == 0.02
