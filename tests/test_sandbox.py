import threading
import time
from types import SimpleNamespace

import pytest

from agentyard import sandbox
from agentyard.sandbox import Sandbox, SandboxDied, SandboxError


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(sandbox, "DYING", 0.6)


class FakeCommands:
    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def run(self, script, command_timeout=None, env=None):
        self.asked.append((script, command_timeout, env))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(**({"stdout": "", "stderr": "", "exit_code": 0, "timed_out": False} | reply))


def box(*replies, death=None):
    commands = FakeCommands(*replies)
    made = Sandbox(SimpleNamespace(commands=commands, files=None), claim_seconds=0.1, cause_of_death=lambda: death)
    return made, commands


def test_short_output_comes_back_whole():
    made, commands = box({"stdout": "3\nhi\n"})
    output = made.run("echo hi", timeout=5)
    assert (output.text, output.exit_code, output.timed_out, output.removed) == ("hi\n", 0, False, 0)
    assert commands.asked[0][1] == 5
    assert commands.asked[0][2]["AGENTYARD_COMMAND"] == "echo hi"


def test_long_output_keeps_both_ends_and_says_what_is_missing():
    head, tail = "a" * sandbox.KEEP, "z" * sandbox.KEEP
    made, _ = box({"stdout": f"50000\n{head}", "stderr": tail})
    output = made.run("noise")
    assert output.removed == 50000 - 2 * sandbox.KEEP
    assert output.text == f"{head}\n[... {output.removed} bytes removed ...]\n{tail}"


def test_a_failing_command_is_an_answer_not_an_error():
    made, _ = box({"stdout": "5\nnope\n", "exit_code": 3})
    assert (made.run("false").exit_code, made.is_alive) == (3, True)


def test_a_timeout_returns_what_was_printed_until_then():
    made, commands = box({"stderr": "Command timed out", "exit_code": 124, "timed_out": True}, {"stdout": "8\nstarted\n"})
    output = made.run("sleep 99", timeout=1)
    assert (output.text, output.exit_code, output.timed_out) == ("started\n", 124, True)
    assert "AGENTYARD_COMMAND" not in (commands.asked[1][2] or {})


def test_a_dead_pod_and_a_broken_connection_are_told_apart():
    with pytest.raises(SandboxDied, match="OOMKilled"):
        box(RuntimeError("unavailable"), death="OOMKilled")[0].run("eat memory")
    with pytest.raises(SandboxError, match="unavailable") as error:
        box(RuntimeError("unavailable"))[0].run("true")
    assert not isinstance(error.value, SandboxDied)


@pytest.mark.parametrize(
    ("path", "inside"), [("a.txt", "a.txt"), ("/workspace/b/../a.txt", "a.txt"), ("./src/x.py", "src/x.py"), ("/workspace", "/")]
)
def test_paths_inside_the_workspace(path, inside):
    assert sandbox.inside(path) == inside


@pytest.mark.parametrize("path", ["/etc/passwd", "../secret", "/workspace/../etc/passwd", "a/../../b", "/workspaces/x"])
def test_paths_outside_the_workspace_are_refused(path):
    with pytest.raises(ValueError, match="/workspace"):
        sandbox.inside(path)


def test_the_claim_is_given_back_whatever_happens(monkeypatch):
    ended = []
    raw = SimpleNamespace(
        commands=None,
        files=None,
        connector=SimpleNamespace(strategy=None),
        health=lambda: None,
        get_pod_name=lambda: "pod",
        terminate=lambda: ended.append(True),
    )
    monkeypatch.setattr(sandbox, "_api", lambda: None)
    monkeypatch.setattr(sandbox, "_client", lambda api: SimpleNamespace(create_sandbox=lambda **options: raw))
    with pytest.raises(ZeroDivisionError), sandbox.claim("tunnel"):
        assert raw.connector.strategy == "tunnel"
        1 / 0  # noqa: B018
    assert ended == [True]


def test_a_claim_that_is_never_ready_is_our_error(monkeypatch):
    def never(**options):
        raise TimeoutError("not ready")

    monkeypatch.setattr(sandbox, "_api", lambda: None)
    monkeypatch.setattr(sandbox, "_client", lambda api: SimpleNamespace(create_sandbox=never))
    with pytest.raises(SandboxError, match="not ready"), sandbox.claim("tunnel"):
        pytest.fail("there is no sandbox to use")


def test_a_wrong_path_is_the_callers_mistake_and_a_lost_connection_is_not():
    def fails(status):
        error = RuntimeError("not found")
        error.status_code = status

        def action(*args, **options):
            raise error

        return Sandbox(SimpleNamespace(commands=None, files=SimpleNamespace(read_to=action)), 0.1, lambda: None)

    with pytest.raises(ValueError, match="not found"):
        fails(404).read("nothing.txt")
    with pytest.raises(SandboxError):
        fails(502).read("a.txt")


def test_a_pod_that_dies_silently_is_noticed_before_the_time_limit(monkeypatch):
    monkeypatch.setattr(sandbox, "LOOK_EVERY", 0.05)
    release = threading.Event()
    commands = SimpleNamespace(run=lambda *args, **options: release.wait(20))
    started = time.monotonic()
    with pytest.raises(SandboxDied, match="OOMKilled"):
        Sandbox(SimpleNamespace(commands=commands), 0.1, lambda: "OOMKilled").run("eat memory", timeout=60)
    release.set()
    assert time.monotonic() - started < 5


def test_a_pod_that_cannot_be_reached_may_still_be_dying():
    looks = iter([None, None, "Evicted"])
    commands = FakeCommands(RuntimeError("could not connect"))
    with pytest.raises(SandboxDied, match="Evicted"):
        Sandbox(SimpleNamespace(commands=commands), 0.1, lambda: next(looks, "Evicted")).run("true")
