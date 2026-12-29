import io
import json
import subprocess
import tarfile
import threading
from contextlib import contextmanager

import pytest

from agentyard.agent import Result, Stop
from agentyard.evals import runner, tasks
from agentyard.sandbox import LIFETIME, Output, SandboxDied, SandboxError, inside


@pytest.fixture
def suite(tmp_path):
    """Two small tasks on disk."""
    for name in ("alpha", "beta"):
        folder = tmp_path / name
        (folder / "workspace").mkdir(parents=True)
        (folder / "solution").mkdir()
        (folder / "workspace" / "in.txt").write_text("in")
        (folder / "solution" / "out.txt").write_text("out")
        (folder / "solution" / "answer.txt").write_text("42")
        (folder / "verify.py").write_text("print('secret answer')")
        (folder / "task.yaml").write_text(f"category: data\nprompt: do {name}\n")
    return tasks.load(tmp_path)


class Pod:
    """Remembers what was put into it; `verdict` is what verify.py will say."""

    def __init__(self, verdict=None):
        self.files, self.commands, self.claim_seconds, self.pod = {}, [], 0.2, "pod"
        self.verdict = verdict or Output("", 0, False, 0.1)

    def unpack(self, folder, archive):
        folder = inside(folder)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            self.files |= {f"{folder}/{m.name}".strip("/"): tar.extractfile(m).read() for m in tar if m.isfile()}

    def write(self, path, content):
        self.files[path] = content if isinstance(content, bytes) else content.encode()

    def read(self, path, limit=0):
        if path not in self.files:
            raise ValueError("not found")
        return self.files[path]

    def pack(self):
        return tasks.pack_files({name: content for name, content in self.files.items()})

    def run(self, command, timeout=60):
        self.commands.append(command)
        return self.verdict


@contextmanager
def pods(monkeypatch, *made):
    left, lock, used = list(made), threading.Lock(), []

    @contextmanager
    def claim(tunnel, pool="warm"):
        with lock:
            pod = left.pop(0) if left else Pod()
            used.append(pod)
        yield pod

    monkeypatch.setattr(runner, "claim", claim)
    yield used


def test_a_task_is_read_from_its_folder(suite):
    assert [(t.id, t.category, t.prompt, t.timeout_s) for t in suite] == [
        ("alpha", "data", "do alpha", 600),
        ("beta", "data", "do beta", 600),
    ]


def test_a_run_remembers_what_it_was_made_with(tmp_path):
    made = runner.made_with("minicpm5", minutes=30)
    assert (made["model"], made["minutes"]) == ("minicpm5", 30)
    assert len(made["commit"]) >= 40
    assert "agentyard-sandbox@sha256:" in made["image"]


def test_a_slow_machine_can_give_every_task_more_time(suite, monkeypatch):
    seen = []
    monkeypatch.setattr(runner.agents, "solve", lambda prompt, model, sandbox, limits, log: seen.append(limits.seconds))
    runner.with_model(None)(suite[0], None, None)
    runner.with_model(None, minutes=30)(suite[0], None, None)
    assert seen == [600, 1800]


def test_any_change_to_a_task_changes_its_version(tmp_path, suite):
    before = suite[0].version
    assert tasks.load(tmp_path)[0].version == before
    (tmp_path / "alpha" / "verify.py").write_text("print('another check')")
    assert tasks.load(tmp_path)[0].version != before
    assert suite[1].version == tasks.load(tmp_path)[1].version


def test_a_task_with_a_wrong_field_is_refused(tmp_path, suite):
    (tmp_path / "alpha" / "task.yaml").write_text("category: data\nprompt: x\ntimeout: 5\n")
    with pytest.raises(ValueError, match=r"alpha.*timeout"):
        tasks.load(tmp_path)


def test_the_agent_never_sees_the_check_or_the_solution(monkeypatch, suite):
    with pods(monkeypatch) as used:
        runner.attempt(suite[0], 1, runner.null, "tunnel")
    working, checking = used
    assert set(working.files) == {"in.txt"}
    assert "verify.py" in checking.files
    assert not any("solution" in name for name in checking.files)


def test_the_check_happens_in_another_pod_with_only_the_results(monkeypatch, suite):
    def agent(task, sandbox, log):
        sandbox.write("made.txt", "by the agent")
        return Result(stop=Stop.FINAL, answer="the answer", steps=3, tokens_in=10, tokens_out=5, model="m")

    with pods(monkeypatch) as used:
        row = runner.attempt(suite[0], 2, agent, "tunnel")
    assert used[1].files["agent/made.txt"] == b"by the agent"
    assert used[1].files["original/in.txt"] == b"in"
    assert used[1].files["answer.txt"] == b"the answer"
    assert (row["task"], row["attempt"], row["passed"], row["stop"], row["tokens"], row["error"]) == ("alpha", 2, True, "final", 15, False)


@pytest.fixture
def open_task(tmp_path):
    folder = tmp_path / "written" / "open-a"
    (folder / "workspace").mkdir(parents=True)
    (folder / "solution").mkdir()
    (folder / "workspace" / "in.txt").write_text("in")
    (folder / "solution" / "report.md").write_text("a good report")
    (folder / "task.yaml").write_text("category: open\nprompt: explain\nrubric: [is right]\n")
    return tasks.load(tmp_path / "written")[0]


def test_an_open_answer_is_kept_for_the_judge(monkeypatch, open_task, tmp_path):
    with pods(monkeypatch) as used:
        row = runner.attempt(open_task, 2, runner.oracle, "tunnel", tmp_path / "run")
    assert len(used) == 1  # nothing to run, so no second pod
    assert (row["passed"], row["error"]) == (None, False)
    assert (tmp_path / "run" / "answers" / "open-a-2.md").read_text() == "a good report"


def test_no_report_is_a_fail_without_asking_the_judge(monkeypatch, open_task, tmp_path):
    with pods(monkeypatch):
        row = runner.attempt(open_task, 1, runner.null, "tunnel", tmp_path / "run")
    assert (row["passed"], row["reason"]) == (False, "there is no report.md")


def test_a_failed_check_tells_why(monkeypatch, suite):
    failed = Output("Traceback ...\nAssertionError: the total is 3, not 4\n", 1, False, 0.1)
    with pods(monkeypatch, Pod(), Pod(failed)):
        row = runner.attempt(suite[0], 1, runner.null, "tunnel")
    assert (row["passed"], row["reason"]) == (False, "AssertionError: the total is 3, not 4")


@pytest.mark.parametrize(
    ("stop", "passed", "error"),
    [
        (Stop.STEP_LIMIT, True, False),
        (Stop.SANDBOX_KILLED, False, False),
        (Stop.SANDBOX_ERROR, False, True),
        (Stop.MODEL_ERROR, False, True),
    ],
)
def test_what_counts_against_the_agent(monkeypatch, suite, stop, passed, error):
    with pods(monkeypatch):
        row = runner.attempt(suite[0], 1, lambda *_: Result(stop=stop), "tunnel")
    assert (row["passed"], row["error"]) == (passed, error)


@pytest.mark.parametrize(("problem", "error"), [(SandboxError("no route"), True), (SandboxDied("OOMKilled"), False)])
def test_a_sandbox_that_breaks_while_checking(monkeypatch, suite, problem, error):
    class Broken(Pod):
        def run(self, command, timeout=60):
            raise problem

    with pods(monkeypatch, Pod(), Broken()):
        row = runner.attempt(suite[0], 1, runner.null, "tunnel")
    assert (row["passed"], row["error"]) == (False, error)  # code that kills the checking pod is the agent's own


def test_leaving_too_much_behind_is_a_fail_but_a_mistake_of_ours_is_not_hidden(monkeypatch, suite):
    class Full(Pod):
        def pack(self):
            raise ValueError("too large")

    with pods(monkeypatch, Full()):
        row = runner.attempt(suite[0], 1, runner.null, "tunnel")
    assert (row["passed"], row["error"], row["reason"]) == (False, False, "too large")

    def mistake(*_):
        raise ValueError("a bug in our code")

    with pods(monkeypatch), pytest.raises(ValueError, match="a bug"):
        runner.attempt(suite[0], 1, mistake, "tunnel")


def test_only_our_own_failures_are_repeated(monkeypatch, suite):
    outcomes = iter([{"error": True}, {"error": False, "passed": False}, {"error": True}, {"error": True}, {"error": True}])
    monkeypatch.setattr(runner, "attempt", lambda *_: next(outcomes))
    assert [row["error"] for row in runner.persist(suite[0], 1, runner.null, "tunnel")] == [True, False]
    assert len(runner.persist(suite[0], 1, runner.null, "tunnel")) == runner.TRIES


def test_a_run_continues_where_it_stopped(monkeypatch, suite, tmp_path):
    out, done, broken = tmp_path / "run", [], {"beta"}

    def attempt(task, number, agent, tunnel, folder=None):
        done.append((task.id, number))
        return {"task": task.id, "attempt": number, "passed": True, "error": task.id in broken}

    monkeypatch.setattr(runner, "attempt", attempt)
    assert len(runner.run(suite, 2, runner.null, "tunnel", out)) == 2  # beta never worked, and is kept apart
    assert len((out / "errors.jsonl").read_text().splitlines()) == 2 * runner.TRIES
    done.clear()
    broken.clear()
    assert len(runner.run(suite, 2, runner.null, "tunnel", out)) == 4
    assert done == [("beta", 1), ("beta", 2)]
    assert [json.loads(line)["task"] for line in (out / "results.jsonl").read_text().splitlines()] == ["alpha", "alpha", "beta", "beta"]


def test_the_oracle_leaves_the_solution_and_the_null_agent_leaves_nothing(monkeypatch, suite):
    with pods(monkeypatch) as used:
        runner.attempt(suite[0], 1, runner.oracle, "tunnel")
        runner.attempt(suite[0], 1, runner.null, "tunnel")
    assert used[1].files["agent/out.txt"] == b"out"
    assert used[1].files["answer.txt"] == b"42"
    assert "agent/answer.txt" not in used[1].files
    assert "agent/out.txt" not in used[3].files
    assert used[3].files["answer.txt"] == b""


def test_no_file_of_a_task_is_ignored_by_git():
    """A rule such as *.log would leave holes in the tasks of everybody who clones the project."""
    ignored = subprocess.run(
        ["git", "status", "--short", "--ignored", "tasks", "examples"], capture_output=True, text=True, check=True, cwd=tasks.FOLDER.parent
    )
    assert [line for line in ignored.stdout.splitlines() if line.startswith("!!") and "__pycache__" not in line] == []


def test_a_try_must_end_before_the_cluster_deletes_its_pod():
    with pytest.raises(ValueError, match="deletes the pod"):
        runner.with_model(None, minutes=LIFETIME)
