"""Retrieval metrics over ranked results. Each case is scored by where its first expected file appears.

hit@5 holds when an expected file appears among the top 5 chunks. MRR@10 is the reciprocal rank of the first
chunk from an expected file within the top 10, and 0 when there is none.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Score:
    hit_at_5: float
    mrr_at_10: float
    first_rank: int | None  # the rank of the first chunk from an expected file, if any came back


def score(ranked_paths: Sequence[str], expected: Collection[str]) -> Score:
    first = next((rank for rank, path in enumerate(ranked_paths, start=1) if path in expected), None)
    return Score(
        hit_at_5=1.0 if first is not None and first <= 5 else 0.0,
        mrr_at_10=1 / first if first is not None and first <= 10 else 0.0,
        first_rank=first,
    )


def mean(scores: Sequence[Score]) -> tuple[float, float]:
    """Mean hit@5 and MRR@10 over every case, misses included."""
    if not scores:
        return 0.0, 0.0
    return sum(item.hit_at_5 for item in scores) / len(scores), sum(item.mrr_at_10 for item in scores) / len(
        scores
    )
