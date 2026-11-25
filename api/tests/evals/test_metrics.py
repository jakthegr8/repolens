"""Retrieval metrics: hit@5 and MRR@10 per case, averaged over every answerable case (spec: evals)."""

from repolens.evals.metrics import Score, mean, score


def test_hit_and_mrr_on_known_ranks() -> None:
    ranked = ["a.py", "b.py", "app/auth.py", "c.py", "app/auth.py"]

    assert score(ranked, {"app/auth.py"}) == Score(hit_at_5=1.0, mrr_at_10=1 / 3, first_rank=3)


def test_missed_case_scores_zero() -> None:
    ranked = [f"other{number}.py" for number in range(10)] + ["app/auth.py"]  # the expected file is 11th

    missed = score(ranked, {"app/auth.py"})

    assert missed == Score(hit_at_5=0.0, mrr_at_10=0.0, first_rank=11)
    assert mean([score(["app/auth.py"], {"app/auth.py"}), missed]) == (0.5, 0.5)  # the miss still counts


def test_sixth_place_misses_hit_at_5_but_counts_for_mrr() -> None:
    ranked = [f"other{number}.py" for number in range(5)] + ["app/auth.py"]

    assert score(ranked, {"app/auth.py"}) == Score(hit_at_5=0.0, mrr_at_10=1 / 6, first_rank=6)


def test_no_results_score_zero() -> None:
    assert score([], {"app/auth.py"}) == Score(hit_at_5=0.0, mrr_at_10=0.0, first_rank=None)
    assert mean([]) == (0.0, 0.0)
