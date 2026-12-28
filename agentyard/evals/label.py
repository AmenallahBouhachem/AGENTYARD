"""A person judges the same answers as the judge, without seeing who wrote them or what the judge said."""

import json
import random
from collections.abc import Callable
from pathlib import Path

from agentyard.evals.judge import read_lines, words
from agentyard.evals.stats import Estimate, kappa
from agentyard.evals.tasks import Task

WORDS = {"y": "yes", "n": "no"}


def label(tasks: list[Task], runs: list[Path], out: Path, ask: Callable[[str], str] = input, show: Callable[[str], None] = print) -> None:
    """Continue where the last session stopped. Every answer is saved at once; q leaves."""
    known = {task.id: task for task in tasks if task.rubric}
    done = {(row["run"], row["task"], row["attempt"]) for row in read_lines(out)}
    waiting = [(run, *file.stem.rsplit("-", 1), file) for run in runs for file in sorted((run / "answers").glob("*.md"))]
    random.Random(1).shuffle(waiting)  # mixed, so that the order does not give the model away
    waiting = [entry for entry in waiting if entry[1] in known and (entry[0].name, entry[1], int(entry[2])) not in done]
    for number, (run, name, attempt, file) in enumerate(waiting, 1):
        text = file.read_text(encoding="utf-8")
        show(f"\n{'=' * 100}\nAnswer {number} of {len(waiting)}\n\nTASK\n{known[name].prompt}\n\nANSWER ({words(text)} words)\n{text}\n")
        verdicts = []
        for point in known[name].rubric:
            while (typed := ask(f"  {point}\n  y / n / q: ").strip().lower()) not in ("y", "n", "q"):
                pass
            if typed == "q":
                return
            verdicts.append(WORDS[typed])
        row = {"run": run.name, "task": name, "attempt": int(attempt), "passed": all(v == "yes" for v in verdicts), "verdicts": verdicts}
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("a", encoding="utf-8") as lines:
            lines.write(json.dumps(row) + "\n")


def agreement(labels: Path, runs: list[Path]) -> tuple[Estimate, Estimate]:
    """Cohen's kappa between person and judge: for whole answers, and for single points."""
    judged = {(run.name, row["task"], row["attempt"]): row for run in runs for row in read_lines(run / "judged.jsonl")}
    pairs = [(row, judged[key]) for row in read_lines(labels) if (key := (row["run"], row["task"], row["attempt"])) in judged]
    if not pairs:
        raise ValueError("no answer has both a label and a judgement")
    answers = kappa([person["passed"] for person, _ in pairs], [machine["passed"] for _, machine in pairs])
    points = [
        (p == "yes", m == "yes", number) for number, (a, b) in enumerate(pairs) for p, m in zip(a["verdicts"], b["verdicts"], strict=True)
    ]
    return answers, kappa(*zip(*points, strict=True))
