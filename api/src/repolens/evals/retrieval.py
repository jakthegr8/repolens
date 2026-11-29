"""Retrieval evals: hit@5 and MRR@10 for every answerable case, per search mode and embedding model.

A full run fetches each GitHub target at its pinned commit and checks every expected file there before it
measures anything, then writes the results file the report is generated from. The CI smoke measures only the
fixture targets, with the model its thresholds name, and fails when the golden set changed since the
thresholds were measured, or when a metric falls below its threshold.
"""

import asyncio
import json
import subprocess
import tempfile
import time
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, TextIO

import psycopg
import yaml
from pydantic import BaseModel, ValidationError, model_validator

from repolens.config import Settings
from repolens.embeddings import MODELS, Embedder, EmbeddingFailed, ModelMissing, VoyageEmbedder, load_embedder
from repolens.evals.golden import GithubTarget, GoldenCase, github_target, golden_hash, load_golden
from repolens.evals.metrics import Score, mean, score
from repolens.ingest import pipeline
from repolens.ingest.chunker import CHUNKER_VERSION, DEFAULT_CHUNKING, Chunking
from repolens.ingest.secrets import GitleaksScanner, SecretScanner
from repolens.ingest.sources import clone_env
from repolens.migrate import migrate
from repolens.retrieval.search import SearchRequest, search

Mode = Literal["hybrid", "dense", "fts"]
MODES: tuple[Mode, ...] = ("hybrid", "dense", "fts")
DEPTH = 10  # results fetched per question: enough for MRR@10


class EvalError(RuntimeError):
    """The eval cannot run as asked; the message says why."""


class _Floor(BaseModel):
    hit_at_5: float
    mrr_at_10: float


class Thresholds(BaseModel):
    golden_hash: str
    embedder: str
    modes: dict[Mode, _Floor]

    @model_validator(mode="after")
    def _every_mode_floored(self) -> "Thresholds":
        if missing := [mode for mode in MODES if mode not in self.modes]:
            raise ValueError(f"the thresholds set no floor for {', '.join(missing)}")
        return self


@dataclass(frozen=True)
class Measured:
    revision: str
    seconds: float  # the ingest, from fetch to store
    chunks: int
    scores: dict[str, dict[str, Score]]  # mode, then case id


def github_url(target: GithubTarget) -> str:
    return f"https://github.com/{target.owner}/{target.name}.git"


def fetch_pinned(url: str, sha: str, dest: Path) -> Path:
    """Check out exactly commit `sha` of the repository at `url` into `dest`, without its history."""
    with tempfile.TemporaryDirectory() as home:
        env = clone_env(Path(home))  # no user or system git config
        try:
            _git(env, "init", "-q", str(dest))
            _git(env, "-C", str(dest), "fetch", "-q", "--depth", "1", "--no-tags", url, sha)
            _git(env, "-C", str(dest), "checkout", "-q", "--detach", "FETCH_HEAD")
            head = _git(env, "-C", str(dest), "rev-parse", "HEAD")
        except subprocess.TimeoutExpired as slow:
            raise EvalError(f"fetching {sha[:7]} from {url} timed out") from slow
        except subprocess.CalledProcessError as failed:
            raise EvalError(
                f"could not fetch {sha[:7]} from {url}: git exited with {failed.returncode}"
            ) from failed
    if head != sha:
        raise EvalError(f"{url} gave commit {head[:7]}, not the pinned {sha[:7]}")
    return dest


def _git(env: dict[str, str], *args: str) -> str:
    command = ["git", *args]
    # The arguments are RepoLens's own, and the URL is built from a validated target.
    done = subprocess.run(command, env=env, capture_output=True, text=True, timeout=600, check=True)  # noqa: S603
    return done.stdout.strip()


def measure(
    settings: Settings,
    embedder: Embedder,
    folder: Path,
    cases: Sequence[GoldenCase],
    scanner: SecretScanner,
    chunking: Chunking = DEFAULT_CHUNKING,
) -> Measured:
    """Ingest `folder`, then ask every case's question in each mode."""
    started = time.perf_counter()
    report = pipeline.ingest(
        settings.model_copy(update={"sources_root": folder.parent}),
        folder.name,
        embedder=embedder,
        scanner=scanner,
        chunking=chunking,
    )
    seconds = time.perf_counter() - started
    if report.index is None or report.last_attempt is not None:
        reason = report.last_attempt.error if report.last_attempt else "no index"
        raise EvalError(f"ingesting {folder.name} failed: {reason}")
    scores = asyncio.run(_ask(settings.database_url, embedder, cases))
    return Measured(report.index.revision, seconds, report.index.chunks, scores)


async def _ask(
    database_url: str, embedder: Embedder, cases: Sequence[GoldenCase]
) -> dict[str, dict[str, Score]]:
    scores: dict[str, dict[str, Score]] = {}
    async with await psycopg.AsyncConnection.connect(database_url) as conn:
        for mode in MODES:
            scores[mode] = {}
            for case in cases:
                request = SearchRequest(q=case.question, mode=mode, k=DEPTH)
                results = await search(conn, embedder, request)
                scores[mode][case.id] = score([hit.path for hit in results.hits], set(case.expected_files))
    return scores


def by_target(cases: Sequence[GoldenCase]) -> dict[str, list[GoldenCase]]:
    grouped: dict[str, list[GoldenCase]] = defaultdict(list)
    for case in cases:
        if case.answerable:
            grouped[case.target].append(case)
    return dict(grouped)


def checkouts(
    cases_by_target: dict[str, list[GoldenCase]],
    fixtures: Path,
    scratch: Path,
    remote: Callable[[GithubTarget], str],
) -> dict[str, Path]:
    """Each target's folder: its fixture, or its GitHub repository fetched into `scratch` at the pinned
    commit, with every expected file checked there before anything is measured."""
    folders: dict[str, Path] = {}
    for target, cases in cases_by_target.items():
        pinned = github_target(target)
        if pinned is None:
            folders[target] = fixtures / target
            continue
        checkout = fetch_pinned(remote(pinned), pinned.sha, scratch / pinned.owner / pinned.name)
        for case in cases:
            for path in case.expected_files:
                if not (checkout / path).is_file():
                    raise EvalError(f"case {case.id}: {path} does not exist at {pinned.sha[:7]}")
        folders[target] = checkout
    total = sum(len(cases) for cases in cases_by_target.values())
    print(f"every expected file of the {total} answerable cases exists at its pinned commit")
    return folders


def full_run(
    golden: Path,
    fixtures: Path,
    *,
    database_url: str,
    embedder_ids: Sequence[str],
    out: Path,
    remote: Callable[[GithubTarget], str] = github_url,
    scanner: SecretScanner | None = None,
) -> dict[str, Any]:
    """Measure every answerable case for each embedder and mode, and write the results to `out`."""
    cases_by_target = by_target(load_golden(golden, fixtures))
    with tempfile.TemporaryDirectory(prefix="repolens-eval-") as scratch:
        folders = checkouts(cases_by_target, fixtures, Path(scratch), remote)

        migrate(database_url)
        settings = Settings(database_url=database_url)
        revisions: dict[str, str] = {}
        runs = []
        measured_ids = []
        for embedder_id in embedder_ids:
            hosted = MODELS[embedder_id].onnx_file is None
            if hosted and settings.voyage_api_key is None:
                print(f"{embedder_id} skipped: VOYAGE_API_KEY is not set")
                continue
            embedder: Embedder | None = None
            rows = []
            try:
                embedder = load_embedder(embedder_id, api_key=settings.voyage_api_key)
                for target, cases in cases_by_target.items():
                    measured = measure(
                        settings, embedder, folders[target], cases, scanner or GitleaksScanner()
                    )
                    pinned = github_target(target)
                    revisions[target] = pinned.sha if pinned else measured.revision
                    for mode in MODES:
                        hit, mrr = mean(list(measured.scores[mode].values()))
                        print(f"{target} {embedder_id} {mode}: hit@5 {hit:.3f}, MRR@10 {mrr:.3f}")
                        rows.append(
                            {
                                "target": target,
                                "embedder": embedder_id,
                                "mode": mode,
                                "cases": len(cases),
                                "hit_at_5": hit,
                                "mrr_at_10": mrr,
                                "ingest_seconds": round(measured.seconds, 1),
                                "first_ranks": {
                                    case_id: item.first_rank
                                    for case_id, item in measured.scores[mode].items()
                                },
                            }
                        )
            # A hosted model can fail for reasons outside the code, such as its account's rate limit: its
            # tokenizer may be missing, a request refused, or an ingest ended by a refusal, which the ingest
            # records and measure() raises as an EvalError. Errors about the golden set or the targets come
            # before this loop. A local model's failure still stops the run.
            except (ModelMissing, EmbeddingFailed, EvalError) as failed:
                if not hosted:
                    raise
                print(f"{embedder_id} failed, so it has no results: {failed}")
                continue
            finally:
                if isinstance(embedder, VoyageEmbedder):
                    print(
                        f"{embedder_id}: Voyage counted {embedder.tokens_used} tokens, documents and queries"
                    )
            runs.extend(rows)
            measured_ids.append(embedder_id)

    if not measured_ids:
        raise EvalError("no embedding model was measured, so no results were written")
    results = {
        "golden_hash": golden_hash(golden, fixtures),
        "chunker_version": CHUNKER_VERSION,
        "models": {embedder_id: MODELS[embedder_id].revision for embedder_id in measured_ids},
        "measured_on": datetime.now(UTC).date().isoformat(),
        "targets": {
            target: {"revision": revisions[target], "cases": len(cases)}
            for target, cases in cases_by_target.items()
        },
        "runs": runs,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n")
    return results


def smoke(
    golden: Path,
    fixtures: Path,
    thresholds_path: Path,
    *,
    database_url: str,
    out: TextIO,
    err: TextIO,
    scanner: SecretScanner | None = None,
) -> int:
    """Measure the fixture targets, and compare each mode's metrics with its thresholds. Returns the exit
    code."""
    try:
        floors = Thresholds.model_validate(yaml.safe_load(thresholds_path.read_text()))
    except ValidationError as invalid:
        print(f"{thresholds_path.name} is invalid: {invalid}", file=err)
        return 1
    current = golden_hash(golden, fixtures)
    if floors.golden_hash != current:
        print(
            f"the golden set or its fixtures changed since the thresholds were measured (recorded"
            f" {floors.golden_hash[:12]}, now {current[:12]}):"
            f" re-measure them and update {thresholds_path.name}",
            file=err,
        )
        return 1
    fixture_cases = [case for case in load_golden(golden, fixtures) if github_target(case.target) is None]
    if not by_target(fixture_cases):
        print("no fixture case was measured: the golden set has no answerable fixture case", file=err)
        return 1
    embedder = load_embedder(floors.embedder)
    migrate(database_url)
    scores: dict[str, list[Score]] = defaultdict(list)
    for target, cases in by_target(fixture_cases).items():
        measured = measure(
            Settings(database_url=database_url),
            embedder,
            fixtures / target,
            cases,
            scanner or GitleaksScanner(),
        )
        for mode in MODES:
            scores[mode] += measured.scores[mode].values()

    failures = []
    for mode in MODES:
        hit, mrr = mean(scores[mode])
        print(f"{mode}: hit@5 {hit:.3f}, MRR@10 {mrr:.3f}", file=out)
        floor = floors.modes[mode]
        for metric, value, minimum in (("hit@5", hit, floor.hit_at_5), ("MRR@10", mrr, floor.mrr_at_10)):
            if value < minimum:
                failures.append(
                    f"{metric} in {mode} mode is {value:.3f}, below its threshold of {minimum:.3f}"
                )
    for failure in failures:
        print(failure, file=err)
    return 1 if failures else 0
