"""Results as Markdown tables."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from agentyard.evals.stats import pass_rate


def read(folder: Path) -> tuple[list[dict], int]:
    """The rows of a run, and how many tries failed because of us."""
    rows = [json.loads(line) for line in (folder / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    errors = folder / "errors.jsonl"
    return rows, len(errors.read_text(encoding="utf-8").splitlines()) if errors.exists() else 0


def table(runs: dict[str, tuple[list[dict], int]]) -> str:
    lines = [
        "| Run | Model | pass@1 | 95% interval | Tasks x tries | Tokens per try | Time, median | Time, p95 | Our errors |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, (rows, errors) in runs.items():
        rate = pass_rate({task: [row["passed"] for row in found] for task, found in _by_task(rows).items()})
        tokens = np.mean([np.mean([row["tokens"] for row in found]) for found in _by_task(rows).values()])
        middle, slow = np.quantile([row["seconds"] for row in rows], [0.5, 0.95])
        tries = max(len(found) for found in _by_task(rows).values())
        lines.append(
            f"| {name} | {Path(rows[0]['model']).stem} | {rate.value:.0%} | {rate.low:.0%} to {rate.high:.0%} | {len(_by_task(rows))} x {tries} "
            f"| {tokens:,.0f} | {middle:.0f} s | {slow:.0f} s | {errors} |"
        )
    names = sorted({row["task"] for rows, _ in runs.values() for row in rows})
    lines += ["", "| Task | " + " | ".join(runs) + " |", "|---" * (len(runs) + 1) + "|"]
    for task in names:
        solved = [[row["passed"] for row in rows if row["task"] == task] for rows, _ in runs.values()]
        lines.append(f"| {task} | " + " | ".join(f"{sum(found)}/{len(found)}" if found else "" for found in solved) + " |")
    return "\n".join(lines)


def _by_task(rows: list[dict]) -> dict[str, list[dict]]:
    tasks = defaultdict(list)
    for row in rows:
        tasks[row["task"]].append(row)
    return dict(tasks)
