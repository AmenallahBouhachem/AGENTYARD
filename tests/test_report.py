import json

import pytest

from agentyard.report import merge, read, table


def save(folder, **files):
    for name, rows in files.items():
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    return folder


def test_the_parts_of_a_run_become_one(tmp_path):
    first = save(tmp_path / "a", results=[row("a", True) | {"attempt": 1}], errors=[{"task": "a"}], made_with=[{"commit": "1"}])
    (first / "answers").mkdir()
    (first / "answers" / "a-1.md").write_text("a report")
    second = save(tmp_path / "b", results=[row("b", False) | {"attempt": 1}])
    merge(tmp_path / "whole", [first, second])
    rows, errors = read(tmp_path / "whole")
    assert ([found["task"] for found in rows], errors) == (["a", "b"], 1)
    assert (tmp_path / "whole" / "answers" / "a-1.md").read_text() == "a report"
    assert "commit" in (tmp_path / "whole" / "made_with.jsonl").read_text()


def test_the_same_try_twice_is_refused(tmp_path):
    parts = [save(tmp_path / name, results=[row("a", True) | {"attempt": 1}]) for name in "ab"]
    with pytest.raises(ValueError, match="a #1"):
        merge(tmp_path / "whole", parts)
    assert not (tmp_path / "whole").exists()


def test_a_run_that_only_waits_for_the_judge_has_no_rate():
    assert "nothing to count yet" in table({"open": ([], 0)})


def row(task, passed, **more):
    return {
        "task": task,
        "category": "data",
        "passed": passed,
        "tokens": 1000,
        "tokens_in": 900,
        "tokens_out": 100,
        "seconds": 10.0,
        "model": "C:/models/small.gguf",
        "stop": "final",
    } | more


def test_the_table_shows_the_rate_with_its_interval_and_the_cost():
    text = table({"first": ([row("a", True), row("a", True), row("b", False, tokens=3000, seconds=30.0)], 2)})
    line = next(line for line in text.splitlines() if "small" in line)
    assert "50%" in line  # each task counts once
    assert "0% to 100%" in line
    assert "2,000" in line
    assert "| 2 |" in line  # our own errors are shown, not hidden


def test_the_cost_uses_one_reference_price_and_says_so():
    text = table({"first": ([row("a", True, tokens_in=10_000, tokens_out=1_000)], 0)})
    assert "| $1.56 |" in text  # 1,000 x (10,000 x 0.12 + 1,000 x 0.36) / 1,000,000
    assert "$0.12" in text
    assert "nobody was charged" in text


def test_the_tasks_are_listed_with_how_often_they_were_solved():
    text = table({"first": ([row("a", True), row("a", False), row("b", False)], 0)})
    assert "| a | 1/2 |" in text
    assert "| b | 0/1 |" in text
