import numpy as np
import pytest

from agentyard.evals.stats import difference, pass_rate


def test_each_task_counts_once_however_often_it_was_tried():
    estimate = pass_rate({"a": [1, 1, 1, 1, 1, 1], "b": [0]})
    assert estimate.value == 0.5


def test_no_doubt_when_every_task_gives_the_same_result():
    estimate = pass_rate({"a": [1, 1], "b": [1, 1]})
    assert (estimate.low, estimate.value, estimate.high) == (1, 1, 1)


def test_more_attempts_on_the_same_tasks_do_not_fake_certainty():
    """Ten attempts on a task are not ten tasks: the interval must stay as wide as the tasks differ."""
    few = pass_rate({f"t{i}": [i % 2] for i in range(20)})
    many = pass_rate({f"t{i}": [i % 2] * 10 for i in range(20)})
    assert (few.low, few.high) == (many.low, many.high)
    assert few.high - few.low > 0.3


def test_the_interval_contains_the_truth_about_as_often_as_it_says():
    rng, hits = np.random.default_rng(1), 0
    for _ in range(300):
        chances = rng.beta(1.2, 0.8, 30)  # true mean 0.6
        estimate = pass_rate({str(i): list(rng.binomial(1, p, 3)) for i, p in enumerate(chances)}, samples=1000)
        hits += estimate.low <= 0.6 <= estimate.high
    assert 0.88 <= hits / 300 <= 0.99


def test_difference_compares_task_by_task():
    base = {"easy": [1, 1, 1], "hard": [0, 0, 0], "gone": [1]}
    same = difference(base, {"easy": [1, 1], "hard": [0, 0]})
    assert (same.low, same.value, same.high) == (0, 0, 0)  # the gap between the two tasks adds no doubt
    worse = difference({f"t{i}": [1] * 3 for i in range(15)}, {f"t{i}": [0 if i < 6 else 1] * 3 for i in range(15)})
    assert worse.value == pytest.approx(-0.4)
    assert worse.high < 0


def test_nothing_to_compare_is_an_error():
    with pytest.raises(ValueError, match="no task"):
        difference({"a": [1]}, {"b": [1]})
