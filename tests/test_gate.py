import json

from agentyard import cli
from agentyard.evals import gate, tasks
from agentyard.evals.gate import Verdict, decide


def rows(passes, attempts=3, tokens=1000, errors=0):
    """15 tasks; `passes` of them are always solved."""
    good = [{"task": f"t{t:02}", "passed": t < passes, "tokens": tokens, "error": False} for t in range(15) for _ in range(attempts)]
    return good + [{"task": "t00", "passed": False, "tokens": 0, "error": True}] * errors


def test_no_change_is_green():
    assert decide(rows(9, 10), rows(9)).verdict is Verdict.GREEN


def test_a_clear_drop_is_red_and_the_lost_tasks_are_named():
    decision = decide(rows(12, 10), rows(6))
    assert decision.verdict is Verdict.RED
    assert "-40" in decision.reason
    assert decision.lost == [f"t{n:02}" for n in range(6, 12)]


def test_one_lost_task_is_not_enough_evidence():
    decision = decide(rows(9, 10), rows(8))
    assert decision.verdict is Verdict.GREEN


def test_an_improvement_is_green():
    assert decide(rows(6, 10), rows(12)).verdict is Verdict.GREEN


def test_using_many_more_tokens_is_red():
    assert decide(rows(9, 10), rows(9, tokens=1290)).verdict is Verdict.GREEN
    decision = decide(rows(9, 10), rows(9, tokens=1400))
    assert decision.verdict is Verdict.RED
    assert "40% more tokens" in decision.reason


def test_our_own_errors_are_neither_a_pass_nor_a_fail():
    assert decide(rows(9, 10), rows(9, errors=2)).verdict is Verdict.GREEN
    assert decide(rows(9, 10), rows(9, errors=10)).verdict is Verdict.INCONCLUSIVE
    assert decide(rows(9, 10), rows(9)[:20]).verdict is Verdict.INCONCLUSIVE  # whole tasks are missing


def test_a_changed_task_needs_a_new_baseline():
    before = [row | {"version": "old"} for row in rows(9, 10)]
    after = [row | {"version": "new" if row["task"] == "t03" else "old"} for row in rows(9)]
    decision = decide(before, after)
    assert decision.verdict is Verdict.INCONCLUSIVE
    assert "t03" in decision.reason


def save(folder, name, found):
    (folder / name).mkdir()
    for file, wanted in (("results.jsonl", False), ("errors.jsonl", True)):
        lines = [json.dumps(row) + "\n" for row in found if row["error"] is wanted]
        if lines:
            (folder / name / file).write_text("".join(lines))
    return str(folder / name)


def test_the_command_reads_many_folders_and_its_exit_code_is_the_verdict(tmp_path, capsys):
    everything = [row | {"model": "m.gguf", "attempt": 1} for row in rows(12, 10)]
    halves = [save(tmp_path, "a", everything[:70]), save(tmp_path, "b", everything[70:])]
    baseline = tmp_path / "main.json"
    assert cli.main(["baseline", *halves, "--out", str(baseline)]) == 0
    assert set(json.loads(baseline.read_text())["rows"][0]) == {"task", "passed", "tokens", "error", "version"}

    same, worse = save(tmp_path, "same", rows(12)), save(tmp_path, "worse", rows(6))
    broken = save(tmp_path, "broken", rows(12, errors=30))
    codes = {
        name: cli.main(["gate", folder, "--baseline", str(baseline)])
        for name, folder in (("same", same), ("worse", worse), ("broken", broken))
    }
    assert codes == {"same": 0, "worse": 1, "broken": 2}
    said = capsys.readouterr().out
    assert "RED" in said
    assert "| t06 | 10/10 | 0/3 |" in said


def test_without_a_baseline_nothing_is_decided(tmp_path, capsys):
    assert cli.main(["gate", save(tmp_path, "a", rows(9)), "--baseline", str(tmp_path / "missing.json")]) == 2
    assert "no baseline" in capsys.readouterr().out


def test_the_tasks_of_the_gate_exist():
    assert len(tasks.load(only=list(gate.TASKS))) == 10


def test_a_task_without_a_baseline_does_not_count_as_more_tokens():
    new_task = [{"task": "new", "passed": True, "tokens": 90_000, "error": False}] * 3
    assert decide(rows(9, 10), rows(9) + new_task).verdict is Verdict.GREEN
