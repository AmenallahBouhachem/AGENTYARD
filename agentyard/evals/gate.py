"""Is this change worse than the baseline, or was it bad luck?"""

import json
from collections import defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from agentyard.evals.stats import difference

# Run on every pull request. A task that is always solved cannot show a loss soon enough, and one that is almost never solved
# cannot show it at all, like fix-csv-reader (1 of 10). fix-cache is left out because it takes the most time.
TASKS = (
    "data-exchange-rates",
    "data-library-loans",
    "data-overtime",
    "data-phone-duplicates",
    "data-stock-below-zero",
    "fix-billing-months",
    "fix-invoice-cents",
    "fix-room-booking",
    "fix-slug",
    "shell-config-chain",
    "shell-log-cleanup",
    "shell-nested-archives",
    "transform-markdown-table",
    "transform-settings",
    "transform-subtitles",
)
BASELINE = Path(__file__).parents[2] / "baselines" / "main.json"
KEPT = ("task", "passed", "tokens", "error", "version")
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
    if changed := sorted(task for task in set(before) & set(after) if before[task][0].get("version") != after[task][0].get("version")):
        return Decision(Verdict.INCONCLUSIVE, f"{', '.join(changed)} changed since the baseline was made; make a new one")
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


def read(folders: list[Path]) -> list[dict]:
    """All attempts in these run folders, with those that failed because of us."""
    files = [folder / name for folder in folders for name in ("results.jsonl", "errors.jsonl")]
    return [json.loads(line) for file in files if file.exists() for line in file.read_text(encoding="utf-8").splitlines()]


def save_baseline(rows: list[dict], path: Path, **about) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = sorted(({key: row.get(key) for key in KEPT} for row in rows if not row["error"]), key=lambda row: row["task"])
    lines = ",\n  ".join(json.dumps(row) for row in kept)
    path.write_text(f'{{\n "about": {json.dumps(about)},\n "rows": [\n  {lines}\n ]\n}}\n', encoding="utf-8", newline="\n")


def explain(decision: Decision, baseline: list[dict], change: list[dict]) -> str:
    """For the summary of the pull request."""
    before, after = _by_task(baseline), _by_task(change)
    lines = [f"## {decision.verdict.upper()}", "", decision.reason, "", "| Task | Baseline | This change |", "|---|---|---|"]
    order = decision.lost + [task for task in sorted(before) if task not in decision.lost]
    return "\n".join(lines + [f"| {task} | {_solved(before[task])} | {_solved(after.get(task, []))} |" for task in order])


def _solved(rows: list[dict]) -> str:
    return f"{sum(row['passed'] for row in rows)}/{len(rows)}"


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
