"""Agent against single-shot, paired by case, with bootstrap intervals (m3-quality, design decision 5)."""

import random
from collections.abc import Sequence
from dataclasses import dataclass

# Parameters: resamples of the cases, and a fixed seed, so the same scores always give the same interval.
RESAMPLES = 10_000
SEED = 0


@dataclass(frozen=True)
class Comparison:
    n: int  # cases scored in both modes
    mean_agent: float | None
    mean_single: float | None
    difference: float | None  # agent minus single-shot
    low: float | None  # the 95% interval of the difference
    high: float | None


def compare(
    pairs: Sequence[tuple[float, float]], *, resamples: int = RESAMPLES, seed: int = SEED
) -> Comparison:
    """Each mode's mean over the paired cases, and their mean difference, with a 95% interval from resampling
    the cases with replacement."""
    n = len(pairs)
    if n == 0:
        return Comparison(0, None, None, None, None, None)
    differences = [agent - single for agent, single in pairs]
    rng = random.Random(seed)  # noqa: S311  # resampling for statistics, not for secrets
    means = sorted(sum(rng.choices(differences, k=n)) / n for _ in range(resamples))
    return Comparison(
        n=n,
        mean_agent=sum(agent for agent, _ in pairs) / n,
        mean_single=sum(single for _, single in pairs) / n,
        difference=sum(differences) / n,
        low=means[round(0.025 * (resamples - 1))],
        high=means[round(0.975 * (resamples - 1))],
    )
