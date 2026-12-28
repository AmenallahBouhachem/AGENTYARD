"""Helpers for verify.py, copied next to it into the checking pod.

The agent's files are in agent/, the original ones in original/, and its final answer is in answer.txt. The agent's code only ever
runs as a child process, and what is expected stays in the parent. So that code can fail, but it cannot declare itself right.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path("/workspace")
AGENT, ORIGINAL = HERE / "agent", HERE / "original"
ANSWER = (HERE / "answer.txt").read_text(encoding="utf-8", errors="replace") if (HERE / "answer.txt").exists() else ""

for _name in ("verify.py", "checking.py"):  # already loaded, and nobody else should read them
    (HERE / _name).unlink(missing_ok=True)


def run(*command: str, timeout: float = 30, stdin: str = "") -> subprocess.CompletedProcess:
    """Run a program on the agent's files."""
    return subprocess.run(command, cwd=AGENT, input=stdin, capture_output=True, text=True, timeout=timeout, check=False)


def call(module: str, function: str, *args, **options):
    """What a function of the agent returns, or RAISES followed by the name of its exception."""
    code = (
        "import importlib, json, sys\n"
        "sys.path.insert(0, '.')\n"
        "module, function, args, options = json.load(sys.stdin)\n"
        "real, sys.stdout = sys.stdout, sys.stderr\n"
        "try: result = getattr(importlib.import_module(module), function)(*args, **options)\n"
        "except Exception as e: result = 'RAISES ' + type(e).__name__\n"
        "real.write('\\n' + json.dumps(result))\n"
    )
    done = run(sys.executable, "-c", code, stdin=json.dumps([module, function, args, options]))
    assert done.returncode == 0, f"{module}.{function} crashed: {done.stderr[-300:]}"
    return json.loads(done.stdout.splitlines()[-1])


def restore(*names: str) -> None:
    """Put original files back, such as the tests that came with the task."""
    for name in names:
        (AGENT / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ORIGINAL / name, AGENT / name)


def unchanged(*names: str) -> None:
    for name in names:
        assert (AGENT / name).exists(), f"{name} is gone"
        assert (AGENT / name).read_bytes() == (ORIGINAL / name).read_bytes(), f"{name} was changed"


def read(name: str) -> str:
    assert (AGENT / name).is_file(), f"there is no file {name}"
    return (AGENT / name).read_text(encoding="utf-8")


def read_json(name: str):
    try:
        return json.loads(read(name))
    except ValueError as e:
        raise AssertionError(f"{name} is not valid JSON: {e}") from None


def numbers(text: str = ANSWER) -> list[float]:
    """Every number in a text, with or without thousands separators."""
    return [float(found.replace(",", "")) for found in re.findall(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?", text)]


def says(value: float, within: float = 0.005) -> None:
    assert any(abs(number - value) <= within for number in numbers()), f"the answer does not say {value}: {ANSWER[:200]!r}"


def mentions(word: str) -> None:
    assert re.search(rf"\b{re.escape(word)}\b", ANSWER, re.IGNORECASE), f"the answer does not mention {word}: {ANSWER[:200]!r}"
