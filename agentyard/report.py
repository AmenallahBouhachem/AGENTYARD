"""Results as Markdown tables."""

import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from agentyard.evals.judge import read_lines
from agentyard.evals.stats import pass_rate

# Dollars for a million tokens read and written. Neither model is sold by the token, so all models get one public reference price: the
# median that https://artificialanalysis.ai/models/minicpm5-15b-a2-5b compares MiniCPM5-15B with (read on 2026-12-28; it does not say which
# models are in it).
PRICE = (0.12, 0.36)


def read(folder: Path) -> tuple[list[dict], int]:
    """The rows of a run, and how many tries failed because of us. Open answers count once they are judged."""
    verdicts = {(row["task"], row["attempt"]): row["passed"] for row in read_lines(folder / "judged.jsonl")}
    rows = read_lines(folder / "results.jsonl")
    rows = [row if row["passed"] is not None else row | {"passed": verdicts.get((row["task"], row["attempt"]))} for row in rows]
    return [row for row in rows if row["passed"] is not None], len(read_lines(folder / "errors.jsonl"))


def merge(out: Path, parts: list[Path]) -> None:
    """One run from parts that ran on different machines."""
    files = {name: [row for part in parts for row in read_lines(part / f"{name}.jsonl")] for name in ("results", "errors", "made_with")}
    tries = Counter(f"{row['task']} #{row['attempt']}" for row in files["results"])
    if twice := [name for name, count in tries.items() if count > 1]:
        raise ValueError(f"more than one result for {', '.join(twice)}")
    if out.exists():
        raise ValueError(f"{out} exists already")
    for part in parts:
        for name in ("answers", "logs"):
            if (part / name).exists():
                shutil.copytree(part / name, out / name, dirs_exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in files.items():
        (out / f"{name}.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def table(runs: dict[str, tuple[list[dict], int]]) -> str:
    lines = [
        "| Run | Model | pass@1 | 95% interval | Tasks x tries | Tokens per try | API cost of 1,000 tries* | Time, median | Time, p95 | Our errors |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, (rows, errors) in runs.items():
        if not rows:
            lines.append(f"| {name} | nothing to count yet | | | | | | | | {errors} |")
            continue
        rate = pass_rate({task: [row["passed"] for row in found] for task, found in _by_task(rows).items()})
        tokens = _per_try(rows, "tokens")
        dollars = (_per_try(rows, "tokens_in") * PRICE[0] + _per_try(rows, "tokens_out") * PRICE[1]) / 1000  # for 1,000 tries
        middle, slow = np.quantile([row["seconds"] for row in rows], [0.5, 0.95])
        tries = max(len(found) for found in _by_task(rows).values())
        lines.append(
            f"| {name} | {Path(rows[0]['model']).stem} | {rate.value:.0%} | {rate.low:.0%} to {rate.high:.0%} | {len(_by_task(rows))} x {tries} "
            f"| {tokens:,.0f} | ${dollars:.2f} | {middle:.0f} s | {slow:.0f} s | {errors} |"
        )
    note = (
        f"\\* What the same tokens would cost at a reference price of ${PRICE[0]} per million read and ${PRICE[1]} per million written, without "
        "a discount for repeated input. The models ran locally and nobody was charged."
    )
    lines += ["", note]
    names = sorted({row["task"] for rows, _ in runs.values() for row in rows})
    lines += ["", "| Task | " + " | ".join(runs) + " |", "|---" * (len(runs) + 1) + "|"]
    for task in names:
        solved = [[row["passed"] for row in rows if row["task"] == task] for rows, _ in runs.values()]
        lines.append(f"| {task} | " + " | ".join(f"{sum(found)}/{len(found)}" if found else "" for found in solved) + " |")
    return "\n".join(lines)


def _per_try(rows: list[dict], what: str) -> float:
    """The average over tasks, so that a task with more tries does not count more."""
    return float(np.mean([np.mean([row[what] for row in found]) for found in _by_task(rows).values()]))


def _by_task(rows: list[dict]) -> dict[str, list[dict]]:
    tasks = defaultdict(list)
    for row in rows:
        tasks[row["task"]].append(row)
    return dict(tasks)
