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


def _bootstrap(per_task: Sequence[float], samples: int) -> Estimate:
    values = np.asarray(per_task, dtype=float)
    rng = np.random.default_rng(0)  # the same data must always give the same verdict
    means = values[rng.integers(0, len(values), (samples, len(values)))].mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return Estimate(float(values.mean()), float(low), float(high))
