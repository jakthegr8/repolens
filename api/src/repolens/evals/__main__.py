"""`python -m repolens.evals`: the CI smoke, full retrieval runs, and the results table.

- `smoke` validates the golden set, then gates keyless retrieval on the fixtures against the thresholds.
- `retrieval` measures every answerable case, for each embedding model and search mode, and writes the
  results file.
- `report` regenerates the results table from that file; with `--check` it only verifies it, as CI does.
"""

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from repolens.embeddings import MODELS
from repolens.evals.golden import GoldenSetError, load_golden
from repolens.evals.report import write_or_check
from repolens.evals.retrieval import EvalError, full_run, smoke

# Default locations in a repository checkout: api/src/repolens/evals/__main__.py -> the repository root.
REPO_ROOT = Path(__file__).resolve().parents[4]
EVALS = REPO_ROOT / "evals"
# The test database server that `make test-db` starts.
DATABASE_URL = os.environ.get(
    "REPOLENS_EVAL_DATABASE_URL", "postgresql://repolens:repolens@127.0.0.1:5433/repolens"
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m repolens.evals", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, purpose in (
        ("smoke", "validate the golden set, then gate retrieval on the fixtures"),
        ("retrieval", "measure retrieval for every model and mode, and write the results"),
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
    report = commands.add_parser("report", help="regenerate the results table from the results file")
    report.add_argument("--results", type=Path, default=EVALS / "results" / "retrieval.json")
    report.add_argument("--table", type=Path, default=EVALS / "results" / "retrieval.md")
    report.add_argument("--check", action="store_true", help="fail if the table is stale, and write nothing")
    args = parser.parse_args(argv)

    if args.command == "report":
        return write_or_check(json.loads(args.results.read_text()), args.table, check=args.check)
    try:
        cases = load_golden(args.golden, args.fixtures)
    except GoldenSetError as exc:
        print(f"golden set invalid: {exc}", file=sys.stderr)
        return 1
    answerable = sum(case.answerable for case in cases)
    print(f"golden set ok: {len(cases)} cases, {answerable} answerable, {len(cases) - answerable} not")
    try:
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


if __name__ == "__main__":
    sys.exit(main())
