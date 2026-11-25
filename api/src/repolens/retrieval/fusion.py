"""Reciprocal rank fusion of the dense and full-text lists (Cormack et al., 2009,
https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)."""

from collections.abc import Sequence
from dataclasses import dataclass

K = 60  # parameter: the constant from the paper, which damps the weight of the very first ranks


@dataclass(frozen=True)
class Fused:
    chunk_id: int
    score: float
    dense_rank: int | None
    fts_rank: int | None


def fuse(*, dense: Sequence[int], fts: Sequence[int], k: int = K) -> list[Fused]:
    """Each chunk scores the sum of 1/(k + rank) over the lists it appears in. Ties break by chunk id, so the
    same lists always give the same order."""
    dense_ranks = {chunk_id: rank for rank, chunk_id in enumerate(dense, start=1)}
    fts_ranks = {chunk_id: rank for rank, chunk_id in enumerate(fts, start=1)}
    fused = []
    for chunk_id in dense_ranks.keys() | fts_ranks.keys():
        ranks = (dense_ranks.get(chunk_id), fts_ranks.get(chunk_id))
        score = sum(1 / (k + rank) for rank in ranks if rank is not None)
        fused.append(Fused(chunk_id, score, *ranks))
    return sorted(fused, key=lambda hit: (-hit.score, hit.chunk_id))
