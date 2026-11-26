"""Agent and single-shot are compared with paired bootstrap intervals (spec: evals)."""

from repolens.evals.stats import compare


def test_constant_difference() -> None:
    result = compare([(1.0, 0.0), (2.0, 1.0), (3.0, 2.0), (1.5, 0.5)])

    assert (result.n, result.difference, result.low, result.high) == (4, 1.0, 1.0, 1.0)
    assert (result.mean_agent, result.mean_single) == (1.875, 0.875)


def test_bootstrap_is_seeded() -> None:
    pairs = [(1.0, 0.0), (0.0, 1.0), (1.0, 1.0), (0.0, 0.0), (1.0, 0.0), (1.0, 0.0)]

    first, second = compare(pairs), compare(pairs)

    assert (first.low, first.high) == (second.low, second.high)
    assert first.low is not None
    assert first.high is not None
    assert first.difference is not None
    assert first.low < first.difference < first.high  # the differences vary, so the interval has width


def test_no_pairs_no_interval() -> None:
    result = compare([])

    assert result.n == 0
    assert (result.mean_agent, result.mean_single, result.difference, result.low, result.high) == (None,) * 5
