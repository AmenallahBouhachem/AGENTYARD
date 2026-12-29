"""Try every task several times, each time in fresh pods, and write down what happened."""

import json
import re
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path

from agentyard import agent as agents
from agentyard.agent import Limits, Result, Stop
from agentyard.evals.tasks import Task, pack_files
from agentyard.kube import run as command
from agentyard.model import Model
from agentyard.sandbox import LIFETIME, SandboxDied, SandboxError, Tunnel, claim

Agent = Callable[[Task, object, Callable[[dict], None]], Result]
CHECKING = Path(__file__).with_name("checking.py")  # never imported here: it belongs into the pod
TRIES = 3  # when the infrastructure fails
NOT_ITS_FAULT = (Stop.SANDBOX_ERROR, Stop.MODEL_ERROR)


def with_model(model: Model, minutes: float | None = None) -> Agent:
    """`minutes` replaces the time limit of every task: on a slow machine, that limit would measure the machine and not the agent."""
    if minutes and minutes > LIFETIME - 10:
        raise ValueError(f"at most {LIFETIME - 10} minutes: the cluster deletes the pod of a try after {LIFETIME}")

    def solve(task, sandbox, log):
        return agents.solve(task.prompt, model, sandbox, Limits(seconds=minutes * 60 if minutes else task.timeout_s), log)

    return solve


def made_with(model: str, minutes: float | None) -> dict:
    """What someone needs to know to repeat a run."""
    root = Path(__file__).parents[2]
    changed = command("git", "-C", root, "status", "--porcelain", "--untracked-files=no").strip()
    image = re.search(r"image: (\S+)", (root / "deploy" / "sandbox.yaml").read_text(encoding="utf-8"))[1]
    commit = command("git", "-C", root, "rev-parse", "HEAD").strip() + (" with changes" if changed else "")
    return {"model": model, "minutes": minutes, "commit": commit, "image": image}


def oracle(task, sandbox, log) -> Result:
    """Leaves the reference solution. If it does not pass everywhere, the evaluation is broken and not the agent."""
    files = task.files("solution")
    answer, commands = files.pop("answer.txt", b"").decode(), files.pop("solve.sh", b"").decode()
    sandbox.unpack(".", pack_files(files))
    if commands:
        sandbox.run(commands)
    return Result(stop=Stop.FINAL, answer=answer, model="oracle")


def null(task, sandbox, log) -> Result:
    """Does nothing. If it passes anywhere, that check accepts anything."""
    return Result(stop=Stop.FINAL, model="null")


def attempt(task: Task, number: int, agent: Agent, tunnel: Tunnel, folder: Path | None = None) -> dict:
    """One try: a row with everything that is worth knowing. `error` means that it says nothing about the agent, and `passed` is
    None for an open answer that has to be judged."""
    result, passed, reason, claim_seconds = Result(stop=Stop.SANDBOX_ERROR), False, "", 0.0
    try:
        with claim(tunnel) as sandbox, _log(folder, task, number) as log:
            claim_seconds = sandbox.claim_seconds
            sandbox.unpack(".", pack_files(task.files("workspace")))
            result = agent(task, sandbox, log)
            if task.rubric and result.stop not in (*NOT_ITS_FAULT, Stop.SANDBOX_KILLED):
                passed, reason = _keep_answer(sandbox, folder, task, number)
                files = None
            else:
                files, reason = _what_it_left(sandbox, result)
        if files is None:
            reason = reason or result.detail or ("" if passed is None else str(result.stop))
        else:
            passed, reason = check(task, files, result.answer, tunnel)
    except SandboxDied as e:
        result.stop, reason = Stop.SANDBOX_KILLED, str(e)
    except SandboxError as e:
        result.stop, reason = Stop.SANDBOX_ERROR, str(e)
    known = asdict(result) | {"tokens": result.tokens_in + result.tokens_out}
    return {
        "task": task.id,
        "version": task.version,
        "category": task.category,
        "attempt": number,
        "passed": passed,
        "error": result.stop in NOT_ITS_FAULT,
        "reason": reason,
        "claim_seconds": round(claim_seconds, 3),
        **{key: round(value, 3) if isinstance(value, float) else value for key, value in known.items()},
    }


def _keep_answer(sandbox, folder: Path | None, task: Task, number: int) -> tuple[bool | None, str]:
    """Save report.md for the judge, who comes later: the large model and the cluster do not fit on one PC together."""
    try:
        text = sandbox.read("report.md", 50_000).decode(errors="replace")
    except ValueError:
        return False, "there is no report.md"
    if folder:
        (folder / "answers").mkdir(parents=True, exist_ok=True)
        (folder / "answers" / f"{task.id}-{number}.md").write_text(text, encoding="utf-8", newline="\n")
    return None, ""


def _what_it_left(sandbox, result: Result) -> tuple[bytes | None, str]:
    if result.stop in (*NOT_ITS_FAULT, Stop.SANDBOX_KILLED):
        return None, ""
    try:
        return sandbox.pack(), ""
    except ValueError as e:  # too much to be a result
        return None, str(e)


def check(task: Task, files: bytes, answer: str, tunnel: Tunnel) -> tuple[bool, str]:
    """Judge the results in a pod that the agent has never been in."""
    with claim(tunnel) as clean:
        clean.unpack("agent", files)
        clean.unpack("original", pack_files(task.files("workspace")))
        clean.write("answer.txt", answer)
        clean.write("checking.py", CHECKING.read_bytes())
        clean.write("verify.py", (task.folder / "verify.py").read_bytes())
        output = clean.run("python verify.py", timeout=120)
    if output.timed_out:
        return False, "the check did not end in time"
    lines = output.text.strip().splitlines()
    return output.exit_code == 0, "" if output.exit_code == 0 else (lines[-1] if lines else f"exit code {output.exit_code}")


def persist(task: Task, number: int, agent: Agent, tunnel: Tunnel, folder: Path | None = None) -> list[dict]:
    """Make a try again if it failed because of us. A failure of the agent is final: repeating it would flatter the agent."""
    rows = [attempt(task, number, agent, tunnel, folder)]
    while rows[-1]["error"] and len(rows) < TRIES:
        rows.append(attempt(task, number, agent, tunnel, folder))
    return rows


def run(
    tasks: list[Task], attempts: int, agent: Agent, tunnel: Tunnel, folder: Path, parallel: int = 1, say=lambda row: None
) -> list[dict]:
    """Continue the run in `folder`: results are kept, and only what is missing is done."""
    folder.mkdir(parents=True, exist_ok=True)
    results, errors = folder / "results.jsonl", folder / "errors.jsonl"
    rows = [json.loads(line) for line in results.read_text(encoding="utf-8").splitlines()] if results.exists() else []
    done = {(row["task"], row["attempt"]) for row in rows}
    left = [(task, number) for number in range(1, attempts + 1) for task in tasks if (task.id, number) not in done]
    with ThreadPoolExecutor(parallel) as pool:
        for finished in as_completed([pool.submit(persist, task, number, agent, tunnel, folder) for task, number in left]):
            for row in finished.result():
                with (errors if row["error"] else results).open("a", encoding="utf-8") as file:
                    file.write(json.dumps(row, ensure_ascii=False) + "\n")
                if not row["error"]:
                    rows.append(row)
                say(row)
    return rows


class _log:
    """Every message and tool call of one try, one JSON object per line."""

    def __init__(self, folder: Path | None, task: Task, number: int):
        self._path = folder / "logs" / f"{task.id}-{number}.jsonl" if folder else None
        self._file, self._lock = None, threading.Lock()

    def __enter__(self) -> Callable[[dict], None]:
        if self._path:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._file = self._path.open("w", encoding="utf-8")
        return self._write

    def _write(self, event: dict) -> None:
        if self._file:
            with self._lock:
                self._file.write(json.dumps(event, ensure_ascii=False) + "\n")
                self._file.flush()

    def __exit__(self, *_):
        if self._file:
            self._file.close()
