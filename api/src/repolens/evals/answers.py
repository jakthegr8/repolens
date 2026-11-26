"""Answer evals: every golden case in agent and single-shot mode against the live model, scored by checks in
code and by the judge (m3-quality, design decisions 2 to 6).

`run_answers` is the loop: the estimate and the cost cap, the checks, the judge, the partial file and the
results. `live` wires it to the real index, graph and model. Tests drive `run_answers` with scripted answers.
"""

import asyncio
import json
import math
import tempfile
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg

from repolens.answering.budgets import Budgets
from repolens.answering.graph import Models, answer, graph_version, load_repository
from repolens.answering.prompts import prompt_version
from repolens.answering.tools import definitions
from repolens.config import Settings
from repolens.embeddings import Embedder, load_embedder
from repolens.evals import retrieval
from repolens.evals.golden import GithubTarget, GoldenCase, github_target, golden_hash, load_golden
from repolens.evals.judge import JUDGE_MODEL, Judgment, judge, judge_version
from repolens.evals.retrieval import EvalError, github_url
from repolens.evals.stats import compare
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner
from repolens.llm import PRICES_AS_OF, Claude, cost_of
from repolens.migrate import migrate

MODES = ("agent", "single_shot")
# Parameters, not measurements: an answer cost $0.015 to $0.029 in M2's live checks; a judgment is a guess.
ANSWER_ESTIMATE_USD = 0.025
JUDGMENT_ESTIMATE_USD = 0.001
MAX_USD = 2.0

Event = tuple[str, dict[str, Any]]
Ask = Callable[[GoldenCase, str], Sequence[Event]]
Judge = Callable[[GoldenCase, dict[str, Any]], tuple[Judgment | None, float | None]]


@dataclass(frozen=True)
class Scored:
    """One case in one mode. A share is 1.0 or 0.0, and None where it does not apply to the case."""

    case: str
    target: str
    mode: str
    answerable: bool
    failed: bool  # the run ended in an error, or with no answer
    outcome: str | None
    answered: float | None  # answerable cases
    refusal: float | None  # unanswerable cases
    citation_validity: float
    expected_file_hit: float | None  # answerable cases
    repaired: bool
    latency_ms: int | None
    ttft_ms: int | None
    cost_usd: float | None
    cache_write_tokens: int
    cache_read_tokens: int
    fact_coverage: float | None = None  # the judge's, or 0.0 when no answer states the facts
    faithfulness: int | None = None  # the judge's, 1 to 5
    judgment_missing: bool = False
    unsupported: tuple[str, ...] = ()


def check(case: GoldenCase, mode: str, events: Sequence[Event]) -> Scored:
    """Score one run's events with the checks in code; the judge's scores come later, from `judged`."""
    named = {name: data for name, data in events}
    usage, final = named.get("usage", {}), named.get("answer")
    models = usage.get("models", {}).values()
    common: dict[str, Any] = {
        "case": case.id,
        "target": case.target,
        "mode": mode,
        "answerable": case.answerable,
        "repaired": any(name == "step" and data.get("kind") == "repair" for name, data in events),
        "latency_ms": usage.get("latency_ms"),
        "ttft_ms": usage.get("ttft_ms"),
        "cost_usd": usage.get("cost_usd"),
        "cache_write_tokens": sum(model.get("cache_write_tokens", 0) for model in models),
        "cache_read_tokens": sum(model.get("cache_read_tokens", 0) for model in models),
    }
    if final is None:  # a failed run states nothing, so it scores zero on every quality check
        return Scored(
            **common,
            failed=True,
            outcome=None,
            answered=0.0 if case.answerable else None,
            refusal=None if case.answerable else 0.0,
            citation_validity=0.0,
            expected_file_hit=0.0 if case.answerable else None,
            fact_coverage=0.0 if case.answerable else None,
        )
    kept, dropped = final["citations"], final["dropped"]
    outcome = final["outcome"]
    return Scored(
        **common,
        failed=False,
        outcome=outcome,
        answered=float(outcome == "answered") if case.answerable else None,
        refusal=None if case.answerable else float(outcome == "not_found"),
        citation_validity=len(kept) / (len(kept) + len(dropped)) if kept or dropped else 1.0,
        expected_file_hit=float(any(cited["path"] in case.expected_files for cited in kept))
        if case.answerable
        else None,
        # Only an answer gets judged; any other outcome on an answerable case states none of its facts.
        fact_coverage=0.0 if case.answerable and outcome != "answered" else None,
    )


def judged(scored: Scored, judgment: Judgment | None) -> Scored:
    """Add the judge's scores. A missing judgment is left out of the judge's means, and counted."""
    if judgment is None:
        return replace(scored, judgment_missing=True, faithfulness=None, fact_coverage=None)
    present = sum(fact.present for fact in judgment.facts)
    return replace(
        scored,
        faithfulness=judgment.faithfulness,
        fact_coverage=present / len(judgment.facts) if judgment.facts else None,
        unsupported=tuple(judgment.unsupported),
    )


def _mean(values: Iterable[float | int | None]) -> float | None:
    present = [value for value in values if value is not None]
    return sum(present) / len(present) if present else None


def _percentile(values: Sequence[int], percent: int) -> int | None:
    """The nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(percent / 100 * len(ordered)) - 1)] if ordered else None


def summarize(rows: Sequence[Scored]) -> dict[str, Any]:
    """One mode's means. Failures count as zeros in the quality checks, while latency and cost are over the
    runs that finished, with the failures counted."""
    finished = [row for row in rows if not row.failed]
    latencies = [row.latency_ms for row in finished if row.latency_ms is not None]
    return {
        "cases": len(rows),
        "failures": len(rows) - len(finished),
        "missing_judgments": sum(row.judgment_missing for row in rows),
        "answered": _mean(row.answered for row in rows),
        "refusal": _mean(row.refusal for row in rows),
        "citation_validity": _mean(row.citation_validity for row in rows),
        "expected_file_hit": _mean(row.expected_file_hit for row in rows),
        "fact_coverage": _mean(row.fact_coverage for row in rows),
        "faithfulness": _mean(row.faithfulness for row in rows),
        "repaired": _mean(float(row.repaired) for row in finished),
        "latency_ms_p50": _percentile(latencies, 50),
        "latency_ms_p95": _percentile(latencies, 95),
        "cost_usd_mean": _mean(row.cost_usd for row in finished),
        "cache_write_tokens": sum(row.cache_write_tokens for row in rows),
        "cache_read_tokens": sum(row.cache_read_tokens for row in rows),
    }


# The measures compared between the modes, and whether a failed run takes part in each.
_COMPARED = {
    "answered": True,
    "refusal": True,
    "citation_validity": True,
    "expected_file_hit": True,
    "fact_coverage": True,
    "faithfulness": True,
    "latency_ms": False,
    "cost_usd": False,
}


def comparisons(rows: Sequence[Scored]) -> dict[str, dict[str, Any]]:
    by_case: dict[str, dict[str, Scored]] = defaultdict(dict)
    for row in rows:
        by_case[row.case][row.mode] = row
    found = {}
    for measure, with_failures in _COMPARED.items():
        pairs = []
        for modes in by_case.values():
            agent, single = modes.get("agent"), modes.get("single_shot")
            if agent is None or single is None or (not with_failures and (agent.failed or single.failed)):
                continue
            first, second = getattr(agent, measure), getattr(single, measure)
            if first is not None and second is not None:
                pairs.append((float(first), float(second)))
        found[measure] = asdict(compare(pairs))
    return found


def estimate(cases: Sequence[GoldenCase]) -> float:
    answerable = sum(case.answerable for case in cases)
    return len(MODES) * (len(cases) * ANSWER_ESTIMATE_USD + answerable * JUDGMENT_ESTIMATE_USD)


def _write(path: Path, results: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")


def run_answers(
    by_target: Mapping[str, Sequence[GoldenCase]],
    *,
    index: Callable[[str], None],
    ask: Ask,
    judge: Judge,
    header: dict[str, Any],
    out: Path,
    partial: Path,
    max_usd: float = MAX_USD,
) -> dict[str, Any]:
    """Ask every case in both modes, target by target, and write the results.

    It refuses to start when the estimate passes `max_usd`. It writes every finished case to `partial`. It
    stops before the next question once the spend has passed the cap, and at once when an answer reports no
    cost or a call fails. Only a complete run writes `out`.
    """
    cases = [case for target_cases in by_target.values() for case in target_cases]
    planned = estimate(cases)
    print(
        f"estimate: ${planned:.2f} for {len(cases)} cases in {len(MODES)} modes, judge included;"
        f" cap ${max_usd:.2f}"
    )
    if planned > max_usd:
        raise EvalError(
            f"the estimate ${planned:.2f} is above the cap ${max_usd:.2f}: raise --max-usd to run"
        )
    rows: list[Scored] = []
    spend = 0.0

    def stopped(why: str) -> EvalError:
        return EvalError(f"{why}; finished cases are in {partial}")

    def keep(row: Scored) -> None:
        rows.append(row)
        _write(
            partial, {**header, "complete": False, "spend_usd": spend, "rows": [asdict(row) for row in rows]}
        )

    for target, target_cases in by_target.items():
        index(target)
        for case in target_cases:
            for mode in MODES:
                # Checked before each question: the last may pass the cap by one answer and one judgment,
                # and a run with nothing left to ask is kept.
                if spend > max_usd:
                    raise stopped(f"the spend ${spend:.3f} passed the cap ${max_usd:.2f}")
                try:
                    events = list(ask(case, mode))
                except Exception as error:  # an API or network failure: what is paid for is already kept
                    raise stopped(f"asking {case.id} in {mode} failed: {type(error).__name__}") from error
                scored = check(case, mode, events)
                usage = dict(events).get("usage")
                if usage is not None and scored.cost_usd is None:
                    keep(scored)
                    raise EvalError(f"{case.id} in {mode} reported no cost, so the cap cannot be enforced")
                spend += scored.cost_usd or 0.0
                final = dict(events).get("answer")
                if case.answerable and final is not None and scored.outcome == "answered":
                    try:
                        judgment, cost = judge(case, final)
                    except Exception as error:  # the answer is kept, with its judgment missing
                        keep(judged(scored, None))
                        raise stopped(
                            f"judging {case.id} in {mode} failed: {type(error).__name__}"
                        ) from error
                    if cost is None:
                        keep(scored)
                        raise EvalError(
                            f"the judgment of {case.id} reported no cost, so the cap cannot be enforced"
                        )
                    spend += cost
                    scored = judged(scored, judgment)
                keep(scored)
                print(f"{case.id} {mode}: {scored.outcome or 'failed'}, ${spend:.3f} spent")
    results: dict[str, Any] = json.loads(
        json.dumps(
            {
                **header,
                "complete": True,
                "spend_usd": round(spend, 6),
                "rows": [asdict(row) for row in rows],
                "summary": {mode: summarize([row for row in rows if row.mode == mode]) for mode in MODES},
                "comparisons": comparisons(rows),
            }
        )
    )
    _write(out, results)
    partial.unlink(missing_ok=True)
    return results


async def _ask(
    database_url: str, embedder: Embedder, api_key: str, models: Models, case: GoldenCase, mode: str
) -> list[Event]:
    claude = Claude(api_key)
    try:
        async with await psycopg.AsyncConnection.connect(database_url) as conn:
            repository = await load_repository(conn)
            if repository is None:
                raise EvalError(f"no index to ask {case.id} against")
            return [
                event
                async for event in answer(
                    conn=conn,
                    repository=repository,
                    embedder=embedder,
                    claude=claude,
                    question=case.question,
                    mode="agent" if mode == "agent" else "single_shot",
                    models=models,
                )
            ]
    finally:
        await claude.aclose()


async def _judge(
    api_key: str, case: GoldenCase, final: dict[str, Any]
) -> tuple[Judgment | None, float | None]:
    claude = Claude(api_key)
    try:
        judgment, usage = await judge(claude, case, final)
    finally:
        await claude.aclose()
    return judgment, cost_of({JUDGE_MODEL: usage})


def live(
    golden: Path,
    fixtures: Path,
    *,
    database_url: str,
    api_key: str,
    out: Path,
    partial: Path,
    max_usd: float = MAX_USD,
    remote: Callable[[GithubTarget], str] = github_url,
) -> dict[str, Any]:
    """The full answer run against the live model, on the test database, one target at a time."""
    cases = load_golden(golden, fixtures)
    by_target: dict[str, list[GoldenCase]] = defaultdict(list)
    for case in cases:
        by_target[case.target].append(case)
    settings = Settings(database_url=database_url)
    models = Models(answer=settings.answer_model, rewrite=settings.rewrite_model)
    header = {
        "golden_hash": golden_hash(golden, fixtures),
        "versions": {
            "prompt": prompt_version(definitions()),
            "graph": graph_version(Budgets()),
            "judge": judge_version(),
        },
        "models": {"answer": models.answer, "rewrite": models.rewrite, "judge": JUDGE_MODEL},
        "measured_on": datetime.now(UTC).date().isoformat(),
        "prices_as_of": PRICES_AS_OF,
    }
    embedder = load_embedder(settings.embedder)
    with tempfile.TemporaryDirectory(prefix="repolens-answers-") as scratch:

        def index(target: str) -> None:
            pinned = github_target(target)
            folder = (
                fixtures / target
                if pinned is None
                else retrieval.fetch_pinned(
                    remote(pinned), pinned.sha, Path(scratch) / pinned.owner / pinned.name
                )
            )
            report = pipeline.ingest(
                settings.model_copy(update={"sources_root": folder.parent}),
                folder.name,
                embedder=embedder,
                scanner=GitleaksScanner(),
            )
            if report.index is None or report.last_attempt is not None:
                raise EvalError(
                    f"ingesting {target} failed:"
                    f" {report.last_attempt.error if report.last_attempt else 'no index'}"
                )

        migrate(database_url)
        return run_answers(
            by_target,
            index=index,
            ask=lambda case, mode: asyncio.run(_ask(database_url, embedder, api_key, models, case, mode)),
            judge=lambda case, final: asyncio.run(_judge(api_key, case, final)),
            header=header,
            out=out,
            partial=partial,
            max_usd=max_usd,
        )
