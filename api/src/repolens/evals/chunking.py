"""The chunking eval: retrieval measured once per chunking variant, with each embedding model it is given.

A variant names a method and a budget: `syntax:1500` follows the syntax tree, as every index does, and
`lines:1500` cuts code into line windows. Every target is ingested once per model and variant, and every
answerable case is asked in each search mode, as the retrieval eval asks it. The results are an experiment's
record: no default changes with them.
"""

import json
import re
import tempfile
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from typing import Any

from repolens.config import Settings
from repolens.embeddings import MODELS, Embedder
from repolens.evals.golden import GithubTarget, github_target, golden_hash, load_golden
from repolens.evals.metrics import mean
from repolens.evals.retrieval import MODES, EvalError, by_target, checkouts, github_url, measure
from repolens.ingest.chunker import CHUNKER_VERSION, Chunking
from repolens.ingest.secrets import GitleaksScanner, SecretScanner
from repolens.migrate import migrate

# Parameters: the sweep `make eval-chunking` runs. Half, once and twice the default budget, and the default
# budget in line windows.
VARIANTS = ("lines:1500", "syntax:750", "syntax:1500", "syntax:3000")
_VARIANT = re.compile(r"(syntax|lines):([1-9][0-9]*)")


def parse_variant(variant: str) -> Chunking:
    match = _VARIANT.fullmatch(variant)
    if match is None:
        raise EvalError(
            f"unknown chunking variant {variant!r}: give syntax or lines and a whole budget,"
            " as in syntax:1500"
        )
    return Chunking(budget=int(match.group(2)), syntax=match.group(1) == "syntax")


def chunking_run(
    golden: Path,
    fixtures: Path,
    *,
    database_url: str,
    embedders: Sequence[Embedder],
    variants: Sequence[str],
    out: Path,
    remote: Callable[[GithubTarget], str] = github_url,
    scanner: SecretScanner | None = None,
) -> dict[str, Any]:
    """Measure every answerable case for each model, variant and mode, and write the results to `out`. Every
    variant is checked before anything is fetched or ingested."""
    chunkings = {variant: parse_variant(variant) for variant in variants}
    cases_by_target = by_target(load_golden(golden, fixtures))
    with tempfile.TemporaryDirectory(prefix="repolens-eval-") as scratch:
        folders = checkouts(cases_by_target, fixtures, Path(scratch), remote)
        migrate(database_url)
        settings = Settings(database_url=database_url)
        revisions: dict[str, str] = {}
        runs = []
        for embedder, (variant, chunking), (target, cases) in product(
            embedders, chunkings.items(), cases_by_target.items()
        ):
            measured = measure(
                settings, embedder, folders[target], cases, scanner or GitleaksScanner(), chunking
            )
            pinned = github_target(target)
            revisions[target] = pinned.sha if pinned else measured.revision
            for mode in MODES:
                hit, mrr = mean(list(measured.scores[mode].values()))
                print(
                    f"{target} {embedder.model_id} {variant} {mode}: {measured.chunks} chunks,"
                    f" hit@5 {hit:.3f}, MRR@10 {mrr:.3f}"
                )
                runs.append(
                    {
                        "target": target,
                        "embedder": embedder.model_id,
                        "variant": variant,
                        "chunker_version": chunking.version,
                        "mode": mode,
                        "cases": len(cases),
                        "chunks": measured.chunks,
                        "hit_at_5": hit,
                        "mrr_at_10": mrr,
                        "ingest_seconds": round(measured.seconds, 1),
                        "first_ranks": {
                            case_id: item.first_rank for case_id, item in measured.scores[mode].items()
                        },
                    }
                )

    results = {
        "golden_hash": golden_hash(golden, fixtures),
        "chunker_version": CHUNKER_VERSION,
        # Each model's pinned revision, as retrieval.json records it. A test's fake has none.
        "models": {
            embedder.model_id: model.revision if (model := MODELS.get(embedder.model_id)) else None
            for embedder in embedders
        },
        "measured_on": datetime.now(UTC).date().isoformat(),
        "targets": {
            target: {"revision": revisions[target], "cases": len(cases)}
            for target, cases in cases_by_target.items()
        },
        "variants": list(chunkings),
        "runs": runs,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n")
    return results
