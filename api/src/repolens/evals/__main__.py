"""`python -m repolens.evals`: the CI smoke, full retrieval runs, and the results table.

- `smoke` validates the golden set, then gates keyless retrieval on the fixtures against the thresholds.
- `retrieval` measures every answerable case, for each embedding model and search mode, and writes the
  results file.
- `chunking` measures the same cases with each local model, once per chunking variant, and writes its own
  results file. It changes no default.
- `answers` asks every golden case in agent and single-shot mode against the live model, scores the answers,
  and writes their results file. It needs `ANTHROPIC_API_KEY`, and stops at its cost cap.
- `report` regenerates the results tables from their files, and the README sections that repeat them; with
  `--check` it only verifies them, as CI does.
"""

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from repolens.config import Settings
from repolens.embeddings import MODELS, load_embedder
from repolens.evals.chunking import VARIANTS, chunking_run
from repolens.evals.golden import GoldenSetError, golden_hash, load_golden
from repolens.evals.report import (
    ReadmeError,
    check_hash,
    readme_with,
    render,
    render_answers,
    render_chunking,
    write_or_check,
)
from repolens.evals.retrieval import EvalError, full_run, smoke

# Default locations in a repository checkout: api/src/repolens/evals/__main__.py -> the repository root.
REPO_ROOT = Path(__file__).resolve().parents[4]
EVALS = REPO_ROOT / "evals"
# The test database server that `make test-db` starts.
DATABASE_URL = os.environ.get(
    "REPOLENS_EVAL_DATABASE_URL", "postgresql://repolens:repolens@127.0.0.1:5433/repolens"
)
# The models that run here, so the chunking eval never sends a repository's chunks to a hosted one.
LOCAL_MODELS = [model_id for model_id, model in MODELS.items() if model.onnx_file is not None]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m repolens.evals", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, purpose in (
        ("smoke", "validate the golden set, then gate retrieval on the fixtures"),
        ("retrieval", "measure retrieval for every model and mode, and write the results"),
        ("chunking", "measure retrieval for each chunking variant and local model, and write the results"),
        ("answers", "ask every case in both modes against the live model, and write the results"),
    ):
        command = commands.add_parser(name, help=purpose)
        command.add_argument("--golden", type=Path, default=EVALS / "golden.yaml")
        command.add_argument("--fixtures", type=Path, default=EVALS / "fixtures")
        command.add_argument("--database-url", default=DATABASE_URL)
    commands.choices["smoke"].add_argument("--thresholds", type=Path, default=EVALS / "thresholds.yaml")
    commands.choices["retrieval"].add_argument("--embedder", action="append", choices=list(MODELS))
    commands.choices["retrieval"].add_argument(
        "--out", type=Path, default=EVALS / "results" / "retrieval.json"
    )
    chunking = commands.choices["chunking"]
    chunking.add_argument(
        "--embedder",
        action="append",
        choices=LOCAL_MODELS,
        help=f"a local model; repeat it for more (default: {', '.join(LOCAL_MODELS)})",
    )
    chunking.add_argument(
        "--variant",
        action="append",
        help=f"syntax:N or lines:N, N the budget; repeat it for more (default: {', '.join(VARIANTS)})",
    )
    chunking.add_argument("--out", type=Path, default=EVALS / "results" / "chunking.json")
    answers = commands.choices["answers"]
    answers.add_argument("--out", type=Path, default=EVALS / "results" / "answers.json")
    answers.add_argument("--partial", type=Path, default=EVALS / "results" / "answers.partial.json")
    answers.add_argument("--max-usd", type=float, default=2.0, help="the cost cap, $2 unless raised")
    report = commands.add_parser("report", help="regenerate the results tables from the results files")
    report.add_argument("--results", type=Path, default=EVALS / "results" / "retrieval.json")
    report.add_argument("--table", type=Path, default=EVALS / "results" / "retrieval.md")
    report.add_argument("--answers-results", type=Path, default=EVALS / "results" / "answers.json")
    report.add_argument("--answers-table", type=Path, default=EVALS / "results" / "answers.md")
    report.add_argument("--chunking-results", type=Path, default=EVALS / "results" / "chunking.json")
    report.add_argument("--chunking-table", type=Path, default=EVALS / "results" / "chunking.md")
    report.add_argument("--golden", type=Path, default=EVALS / "golden.yaml")
    report.add_argument("--fixtures", type=Path, default=EVALS / "fixtures")
    report.add_argument("--readme", type=Path, default=REPO_ROOT / "README.md")
    report.add_argument("--check", action="store_true", help="fail if a table is stale, and write nothing")
    args = parser.parse_args(argv)

    if args.command == "report":
        return _report(args)
    try:
        cases = load_golden(args.golden, args.fixtures)
    except GoldenSetError as exc:
        print(f"golden set invalid: {exc}", file=sys.stderr)
        return 1
    answerable = sum(case.answerable for case in cases)
    print(f"golden set ok: {len(cases)} cases, {answerable} answerable, {len(cases) - answerable} not")
    key = Settings().anthropic_api_key
    if args.command == "answers" and key is None:
        print("ANTHROPIC_API_KEY is not set: answer evals call the live model", file=sys.stderr)
        return 2
    try:
        if args.command == "answers" and key is not None:
            from repolens.evals.answers import live  # here, so the other commands never load the graph

            live(
                args.golden,
                args.fixtures,
                database_url=args.database_url,
                api_key=key.get_secret_value(),
                out=args.out,
                partial=args.partial,
                max_usd=args.max_usd,
            )
            return 0
        if args.command == "chunking":
            chunking_run(
                args.golden,
                args.fixtures,
                database_url=args.database_url,
                # Each model is fetched if missing and loaded before any target, so a failure stops the run
                # before anything is ingested.
                embedders=[
                    load_embedder(model_id) for model_id in dict.fromkeys(args.embedder or LOCAL_MODELS)
                ],
                variants=args.variant or list(VARIANTS),
                out=args.out,
            )
            return 0
        if args.command == "smoke":
            return smoke(
                args.golden,
                args.fixtures,
                args.thresholds,
                database_url=args.database_url,
                out=sys.stdout,
                err=sys.stderr,
            )
        full_run(
            args.golden,
            args.fixtures,
            database_url=args.database_url,
            embedder_ids=args.embedder or list(MODELS),
            out=args.out,
        )
    except EvalError as exc:
        print(f"eval stopped: {exc}", file=sys.stderr)
        return 1
    return 0


def _report(args: argparse.Namespace) -> int:
    """The tables and their README sections: retrieval always, answers once a live run has written its
    results, and chunking, which has no README section, once a sweep has. A bad README marker fails the
    report before anything is written."""
    current = golden_hash(args.golden, args.fixtures)
    retrieval = json.loads(args.results.read_text())
    answers = json.loads(args.answers_results.read_text()) if args.answers_results.exists() else None
    chunking = json.loads(args.chunking_results.read_text()) if args.chunking_results.exists() else None
    for results, results_path, table in (
        (answers, args.answers_results, args.answers_table),
        (chunking, args.chunking_results, args.chunking_table),
    ):
        if results is None and table.exists():
            print(f"{table} exists, but {results_path} does not", file=sys.stderr)
            return 1
    tables = {"retrieval": render(retrieval)}
    if answers is not None:
        tables["answers"] = render_answers(answers)
    try:
        readme, stale = readme_with(args.readme.read_text(), tables, args.readme)
    except ReadmeError as bad:
        print(bad, file=sys.stderr)
        return 1
    code = (check_hash(retrieval, args.results, current) if args.check else 0) or write_or_check(
        retrieval, args.table, check=args.check, rendered=tables["retrieval"]
    )
    if answers is None:
        print("no answer results yet")
    else:
        answers_code = (
            check_hash(answers, args.answers_results, current) if args.check else 0
        ) or write_or_check(answers, args.answers_table, check=args.check, rendered=tables["answers"])
        code = code or answers_code
    if chunking is not None:
        chunking_code = (
            check_hash(chunking, args.chunking_results, current) if args.check else 0
        ) or write_or_check(
            chunking, args.chunking_table, check=args.check, rendered=render_chunking(chunking)
        )
        code = code or chunking_code
    if not args.check:
        if stale:
            args.readme.write_text(readme)
        return code
    for name in stale:
        print(
            f"{args.readme}: its {name} section does not match its results;"
            " run `python -m repolens.evals report`",
            file=sys.stderr,
        )
    return code or int(bool(stale))


if __name__ == "__main__":
    sys.exit(main())
