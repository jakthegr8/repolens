"""`python -m repolens.evals smoke`: the fast eval gate that runs in CI."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from repolens.evals.golden import GoldenSetError, load_golden

# Default locations in a repository checkout: api/src/repolens/evals/__main__.py -> the repository root.
REPO_ROOT = Path(__file__).resolve().parents[4]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m repolens.evals")
    commands = parser.add_subparsers(dest="command", required=True)
    smoke = commands.add_parser("smoke", help="validate the golden set and its fixtures")
    smoke.add_argument("--golden", type=Path, default=REPO_ROOT / "evals" / "golden.yaml")
    smoke.add_argument("--fixtures", type=Path, default=REPO_ROOT / "evals" / "fixtures")
    args = parser.parse_args(argv)

    try:
        cases = load_golden(args.golden, args.fixtures)
    except GoldenSetError as exc:
        print(f"golden set invalid: {exc}", file=sys.stderr)
        return 1
    answerable = sum(case.answerable for case in cases)
    print(f"golden set ok: {len(cases)} cases, {answerable} answerable, {len(cases) - answerable} not")
    return 0


if __name__ == "__main__":
    sys.exit(main())
