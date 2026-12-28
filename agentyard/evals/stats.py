"""How good, and how sure. Tasks are resampled, never attempts: ten attempts on one task are not ten tasks."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Estimate:
    value: float
    low: float  # 95% interval
    high: float


def pass_rate(attempts: Mapping[str, Sequence[int]], samples: int = 10_000) -> Estimate:
    """pass@1: the chance that a single attempt solves a task. `attempts` holds 0 or 1 for each try of each task."""
    if not attempts:
        raise ValueError("there is no task")
    return _bootstrap([np.mean(attempts[task]) for task in sorted(attempts)], samples)


def difference(before: Mapping[str, Sequence[int]], after: Mapping[str, Sequence[int]], samples: int = 10_000) -> Estimate:
    """How much pass@1 changed, on the tasks that both runs have. Comparing each task with itself removes the luck of the choice of tasks."""
    shared = sorted(set(before) & set(after))
    if not shared:
        raise ValueError("no task is in both runs")
    return _bootstrap([np.mean(after[task]) - np.mean(before[task]) for task in shared], samples)


def kappa(first: Sequence, second: Sequence, groups: Sequence[int] | None = None, samples: int = 10_000) -> Estimate:
    """Cohen's kappa: how much two judges agree beyond what luck would give. `groups` holds what belongs together, such as the
    points of one answer, so that the interval does not treat them as independent."""
    pairs, groups = (
        np.column_stack([np.asarray(first, bool), np.asarray(second, bool)]),
        np.asarray(range(len(first)) if groups is None else groups),
    )
    members = [np.flatnonzero(groups == group) for group in np.unique(groups)]
    # how often each group has: both yes, only the first, only the second, both no
    counts = np.array([[np.sum((pairs[m] == kind).all(axis=1)) for kind in ((1, 1), (1, 0), (0, 1), (0, 0))] for m in members])
    rng = np.random.default_rng(0)
    values = _kappa(counts[rng.integers(0, len(counts), (samples, len(counts)))].sum(axis=1))
    low, high = np.quantile(values, [0.025, 0.975])
    return Estimate(float(_kappa(counts.sum(axis=0)[None])[0]), float(low), float(high))


def _kappa(counts: np.ndarray) -> np.ndarray:
    both, first, second, none = counts.T / counts.sum(axis=1)
    luck = (both + first) * (both + second) + (none + first) * (none + second)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(luck < 1, (both + none - luck) / (1 - luck), 1.0)  # both always said the same single thing


def _bootstrap(per_task: Sequence[float], samples: int) -> Estimate:
    values = np.asarray(per_task, dtype=float)
    rng = np.random.default_rng(0)  # the same data must always give the same verdict
    means = values[rng.integers(0, len(values), (samples, len(values)))].mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return Estimate(float(values.mean()), float(low), float(high))
