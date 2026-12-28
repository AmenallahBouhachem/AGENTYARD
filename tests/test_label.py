import json

from agentyard.evals import label, tasks

TASK = {"category": "open", "prompt": "explain", "rubric": ["is right", "is short"]}


def setup(tmp_path):
    folder = tmp_path / "tasks" / "open-a"
    (folder / "workspace").mkdir(parents=True)
    (folder / "task.yaml").write_text(json.dumps(TASK))
    runs = []
    for model in ("minicpm5", "nanbeige"):
        answers = tmp_path / model / "answers"
        answers.mkdir(parents=True)
        for n in (1, 2):
            (answers / f"open-a-{n}.md").write_text(f"text {n} of a model")
        runs.append(tmp_path / model)
    return tasks.load(tmp_path / "tasks"), runs


def test_labels_are_saved_one_by_one_and_continue(tmp_path):
    suite, runs = setup(tmp_path)
    out, shown = tmp_path / "labels.jsonl", []
    typed = iter(["y", "maybe", "n", "y", "y", "q"])  # "maybe" is asked again, q stops
    label.label(suite, runs, out, ask=lambda _: next(typed), show=shown.append)
    saved = [json.loads(line) for line in out.read_text().splitlines()]
    assert [row["verdicts"] for row in saved] == [["yes", "no"], ["yes", "yes"]]
    typed = iter(["n", "n", "n", "n"])
    label.label(suite, runs, out, ask=lambda _: next(typed), show=shown.append)
    saved = [json.loads(line) for line in out.read_text().splitlines()]
    assert len({(row["run"], row["task"], row["attempt"]) for row in saved}) == 4


def test_the_model_is_not_shown(tmp_path):
    suite, runs = setup(tmp_path)
    shown, typed = [], iter(["y"] * 8)
    label.label(suite, runs, tmp_path / "labels.jsonl", ask=lambda _: next(typed), show=shown.append)
    assert "minicpm5" not in "".join(shown)
    assert "nanbeige" not in "".join(shown)
    assert "5 words" in shown[0]


def test_agreement_compares_the_same_answers(tmp_path):
    suite, runs = setup(tmp_path)
    typed = iter(["y", "y", "y", "n", "y", "y", "n", "n"])
    out = tmp_path / "labels.jsonl"
    label.label(suite, runs, out, ask=lambda _: next(typed), show=lambda _: None)
    for run in runs:  # a judge that agrees with everything
        rows = [row for row in map(json.loads, out.read_text().splitlines()) if row["run"] == run.name]
        kept = ({"task": r["task"], "attempt": r["attempt"], "passed": r["passed"], "verdicts": r["verdicts"]} for r in rows)
        (run / "judged.jsonl").write_text("".join(json.dumps(row) + "\n" for row in kept))
    answers, points = label.agreement(out, runs)
    assert (answers.value, points.value) == (1, 1)
