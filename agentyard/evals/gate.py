"""Is this change worse than the baseline, or was it bad luck?"""

from collections import defaultdict
from dataclasses import dataclass, field
from enum import StrEnum

from agentyard.evals.stats import difference

DROP = 0.10  # smaller drops are never red, even if they are certain
MORE_TOKENS = 0.30
ERRORS = 0.10  # share of attempts that may fail because of us


class Verdict(StrEnum):
    GREEN = "green"
    RED = "red"
    INCONCLUSIVE = "inconclusive"


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: str
    lost: list[str] = field(default_factory=list)  # tasks solved less often than before, worst first


def decide(baseline: list[dict], change: list[dict]) -> Decision:
    """Each row is one attempt: task, passed, tokens, and error if it says nothing about the agent."""
    before, after = _by_task(baseline), _by_task(change)
    errors = sum(row["error"] for row in change)
    if missing := sorted(set(before) - set(after)):
        return Decision(Verdict.INCONCLUSIVE, f"no result for {', '.join(missing)}; run it again")
    if errors > ERRORS * len(change):
        return Decision(Verdict.INCONCLUSIVE, f"{errors} of {len(change)} attempts failed because of the infrastructure; run it again")

    passed = {
        name: {task: [row["passed"] for row in rows] for task, rows in run.items()} for name, run in (("before", before), ("after", after))
    }
    change_in = difference(passed["before"], passed["after"])
    said = f"pass@1 changed by {change_in.value * 100:+.0f} points (95% interval {change_in.low * 100:+.0f} to {change_in.high * 100:+.0f})"
    drops = {task: _mean(passed["after"][task]) - _mean(passed["before"][task]) for task in before}
    lost = sorted((task for task in drops if drops[task] < 0), key=lambda task: (drops[task], task))
    if change_in.value <= -DROP and change_in.high < 0:
        return Decision(Verdict.RED, said, lost)

    more = _tokens(after) / _tokens(before) - 1
    if more > MORE_TOKENS:
        return Decision(Verdict.RED, f"{more:.0%} more tokens for each task; {said}", lost)
    return Decision(Verdict.GREEN, f"{said}; {more:+.0%} tokens", lost)


def _by_task(rows: list[dict]) -> dict[str, list[dict]]:
    tasks = defaultdict(list)
    for row in rows:
        if not row["error"]:
            tasks[row["task"]].append(row)
    return dict(tasks)


def _tokens(run: dict[str, list[dict]]) -> float:
    return _mean([_mean([row["tokens"] for row in rows]) for rows in run.values()])


def _mean(values) -> float:
    return sum(values) / len(values)
