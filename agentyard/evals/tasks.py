"""A task is a folder: what the agent gets, how its result is checked, and a solution that proves the task can be solved.

tasks/<id>/task.yaml    category, prompt, and timeout_s if 600 seconds are not right
tasks/<id>/workspace/   the files the agent starts with
tasks/<id>/verify.py    runs in a second pod, never shown to the agent; an exception or a wrong exit code means "not solved"
                            (open tasks have none: the agent writes report.md, and a judge compares it with the rubric in task.yaml)
tasks/<id>/solution/    files that solve it, solve.sh if commands are needed, and answer.txt if the final answer matters
"""

import hashlib
import io
import tarfile
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import yaml

FOLDER = Path(__file__).parents[2] / "tasks"
CATEGORIES = ("data", "fix", "transform", "shell", "open")


@dataclass(frozen=True)
class Task:
    id: str
    category: str
    prompt: str
    folder: Path
    timeout_s: int = 600
    rubric: list[str] = field(default_factory=list)

    @cached_property
    def version(self) -> str:
        """Changes with every file of the task, because results of different versions cannot be compared."""
        seal = hashlib.sha256((self.folder / "task.yaml").read_bytes().replace(b"\r", b""))
        check = self.folder / "verify.py"
        for name, content in (self.files("workspace") | ({"verify.py": check.read_bytes()} if check.exists() else {})).items():
            seal.update(name.encode() + content.replace(b"\r", b""))
        return seal.hexdigest()[:12]

    def files(self, part: str) -> dict[str, bytes]:
        root = self.folder / part
        return {
            path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(root.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts
        }


def load(folder: Path = FOLDER, only: list[str] | None = None) -> list[Task]:
    found = []
    for path in sorted(folder.glob("*/task.yaml")):
        fields = yaml.safe_load(path.read_text(encoding="utf-8"))
        name = path.parent.name
        if unknown := set(fields) - {"category", "prompt", "timeout_s", "rubric"}:
            raise ValueError(f"task {name}: unknown field {', '.join(sorted(unknown))}")
        if fields.get("category") not in CATEGORIES:
            raise ValueError(f"task {name}: the category must be one of {', '.join(CATEGORIES)}")
        if (fields["category"] == "open") != bool(fields.get("rubric")):
            raise ValueError(f"task {name}: open tasks need a rubric, and only they have one")
        if not fields.get("rubric") and not (path.parent / "verify.py").exists():
            raise ValueError(f"task {name}: verify.py is missing")
        found.append(Task(name, folder=path.parent, **{**fields, "prompt": fields["prompt"].strip()}))
    if only and (missing := set(only) - {task.id for task in found}):
        raise ValueError(f"no task called {', '.join(sorted(missing))}")
    return [task for task in found if not only or task.id in only]


def pack_files(files: dict[str, bytes]) -> bytes:
    """A tar archive, built in memory: what an agent made is never written to this computer's disk."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, content in files.items():
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode = len(content), 0o644
            tar.addfile(entry, io.BytesIO(content))
    return buffer.getvalue()
