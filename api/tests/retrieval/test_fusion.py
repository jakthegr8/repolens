"""Hybrid search fuses the dense and full-text lists with reciprocal rank fusion (spec: retrieval)."""

from repolens.retrieval.fusion import Fused, fuse


def test_rrf_on_known_ranks() -> None:
    # Chunk 7 is first in dense results only; chunk 9 is second in both lists.
    fused = fuse(dense=[7, 9], fts=[3, 9], k=60)
    by_id = {hit.chunk_id: hit for hit in fused}

    assert fused[0].chunk_id == 9
    assert by_id[9] == Fused(chunk_id=9, score=2 / 62, dense_rank=2, fts_rank=2)
    assert by_id[7] == Fused(chunk_id=7, score=1 / 61, dense_rank=1, fts_rank=None)


def test_rrf_ties_are_deterministic() -> None:
    # Chunks 5 and 2 score the same, 1/61 each, so the lower id comes first, whatever the input order.
    for dense, fts in [([5], [2]), ([2], [5])]:
        assert [hit.chunk_id for hit in fuse(dense=dense, fts=fts)] == [2, 5]


def test_rrf_with_one_list_empty() -> None:
    assert [hit.chunk_id for hit in fuse(dense=[4, 1], fts=[])] == [4, 1]
    assert fuse(dense=[], fts=[]) == []
