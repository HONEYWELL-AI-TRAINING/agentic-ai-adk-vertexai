"""The few statistics a scorecard needs, in the standard library (guide §4.5)."""

from __future__ import annotations

import math
import random
from collections import Counter


def wilson(k: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson interval for ``k`` successes in ``n`` cases (``k`` may be fractional when repeats are averaged)."""
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return centre - half, centre + half


def paired_bootstrap(base: list[float], cand: list[float], rounds: int = 5000, seed: int = 7) -> tuple[float, float, float]:
    """Mean per-case delta (candidate - baseline) and its 95% bootstrap interval. Lists are aligned by case."""
    deltas = [c - b for b, c in zip(base, cand)]
    if not deltas:
        return 0.0, 0.0, 0.0
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(deltas, k=len(deltas))) / len(deltas) for _ in range(rounds))
    return sum(deltas) / len(deltas), means[int(0.025 * rounds)], means[int(0.975 * rounds)]


def kappa(a: list[str], b: list[str]) -> float:
    """Cohen's kappa: agreement between two raters, corrected for chance."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    chance = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n**2
    return 1.0 if chance == 1 else (observed - chance) / (1 - chance)


def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile; ``q`` in 0..1."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]
