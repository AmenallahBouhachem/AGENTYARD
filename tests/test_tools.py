import json

import pytest
from fakes import FakeSandbox

from agentyard import tools
from agentyard.sandbox import Output


def use(name, sandbox=None, **arguments):
    return tools.call(sandbox or FakeSandbox(), name, json.dumps(arguments))


def test_python_code_reaches_the_pod_unchanged():
    sandbox = FakeSandbox()
    use("run_python", sandbox, code="print('it\\'s $HOME')")
    assert sandbox.commands == ["python -c 'print('\"'\"'it\\'\"'\"'s $HOME'\"'\"')'"]


def test_failures_and_timeouts_are_told_to_the_model():
    assert use("shell", FakeSandbox(Output("no such file\n", 2, False, 0.1)), command="x") == "no such file\n[exit code 2]"
    assert use("shell", FakeSandbox(Output("", 124, True, 60)), command="x") == "[stopped after 60 s, the limit]"


def test_files():
    sandbox = FakeSandbox()
    assert use("files", sandbox, action="write", path="a.txt", content="hé") == "wrote 3 bytes to a.txt"
    assert use("files", sandbox, action="read", path="a.txt") == "hé"


@pytest.mark.parametrize(
    ("name", "arguments", "message"),
    [
        ("shell", {}, "command"),
        ("shell", {"command": 5}, "command"),
        ("shell", {"command": "ls", "sudo": True}, "sudo"),
        ("files", {"action": "delete", "path": "a"}, "action"),
        ("files", {"action": "write", "path": "a"}, "content"),
        ("files", {"action": "read", "path": "/workspace"}, "is a folder"),
        ("files", {"action": "read", "path": "/etc/passwd"}, "outside"),
    ],
)
def test_wrong_arguments_are_explained_and_nothing_runs(name, arguments, message):
    sandbox = FakeSandbox()
    answer = use(name, sandbox, **arguments)
    assert answer.startswith("error: ")
    assert message in answer
    assert not sandbox.commands
