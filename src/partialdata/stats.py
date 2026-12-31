"""Intervals and paired tests. The task is the unit of resampling throughout.

Every model answers the same tasks under every arm, so outcomes for one task are
correlated. Resampling tasks (with all their models attached) respects that.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

import numpy as np

N_RESAMPLES = 10_000
SEED = 20270101
_Z95 = 1.959963984540054


@dataclass(frozen=True)
class Estimate:
    point: float
    low: float
    high: float


def wilson(successes: int, n: int) -> Estimate:
    """95% interval for one proportion; behaves at 0% and 100%."""
    if n <= 0 or not 0 <= successes <= n:
        raise ValueError("need 0 <= successes <= n and n > 0")
    p, z2 = successes / n, _Z95**2
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = _Z95 * sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return Estimate(p, max(0.0, centre - half), min(1.0, centre + half))


def _resampled_rows(n: int) -> np.ndarray:
    return np.random.default_rng(SEED).integers(0, n, (N_RESAMPLES, n))


def paired_difference(a: np.ndarray, b: np.ndarray) -> Estimate:
    """Mean of a - b with a task bootstrap interval. Rows are tasks, columns models."""
    per_task = _per_task_difference(a, b)
    means = per_task[_resampled_rows(len(per_task))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return Estimate(float(per_task.mean()), float(low), float(high))


def sign_flip_p(a: np.ndarray, b: np.ndarray) -> float:
    """Two-sided paired permutation test: swap the arm labels within each task."""
    per_task = _per_task_difference(a, b)
    signs = np.random.default_rng(SEED).choice([-1.0, 1.0], (N_RESAMPLES, len(per_task)))
    null = np.abs((signs * per_task).mean(axis=1))
    extreme = int((null >= abs(per_task.mean()) - 1e-12).sum())
    return (extreme + 1) / (N_RESAMPLES + 1)


def ratio(numerator: np.ndarray, denominator: np.ndarray) -> Estimate:
    """sum(numerator) / sum(denominator) with a task bootstrap interval.

    Used for energy per correct answer. Infinite when nothing was correct.
    """
    num, den = _by_task(numerator), _by_task(denominator)
    if num.shape != den.shape:
        raise ValueError("inputs must have the same shape")
    rows = _resampled_rows(len(num))
    with np.errstate(divide="ignore", invalid="ignore"):
        samples = num[rows].sum(axis=1) / den[rows].sum(axis=1)
        point = num.sum() / den.sum()
    low, high = np.percentile(samples, [2.5, 97.5], method="nearest")
    return Estimate(float(point), float(low), float(high))


def holm(p_values: dict[str, float]) -> dict[str, float]:
    """Holm-adjusted p-values, keyed as given."""
    adjusted: dict[str, float] = {}
    running = 0.0
    for rank, (name, p) in enumerate(sorted(p_values.items(), key=lambda kv: kv[1])):
        running = max(running, min(1.0, p * (len(p_values) - rank)))
        adjusted[name] = running
    return {name: adjusted[name] for name in p_values}


def _by_task(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    return x if x.ndim == 1 else x.sum(axis=1)


def _per_task_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if a.shape != b.shape or len(a) == 0:
        raise ValueError("inputs must be non-empty and have the same shape")
    diff = a - b
    return diff if diff.ndim == 1 else diff.mean(axis=1)
