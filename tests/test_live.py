"""Against the real cluster: uv run pytest -m cluster"""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fakes import FakeModel, calls, says

from agentyard.agent import Stop, solve
from agentyard.kube import NAMESPACE, kubectl
from agentyard.sandbox import KEEP, SandboxDied, Tunnel, claim

pytestmark = pytest.mark.cluster


@pytest.fixture(scope="module")
def tunnel():
    with Tunnel() as opened:
        yield opened


@pytest.fixture(scope="module")
def box(tunnel):
    with claim(tunnel) as sandbox:
        yield sandbox


def test_files_and_commands_share_one_workspace(box):
    box.write("data/in.txt", "héllo\n")
    assert box.run("cat data/in.txt | tr a-z A-Z > out.txt; cat out.txt").text.lower() == "héllo\n"
    assert box.read("/workspace/out.txt").decode().lower() == "héllo\n"
    assert [entry.name for entry in box.list("data")] == ["in.txt"]
    with pytest.raises(ValueError, match="not"):
        box.read("missing.txt")


def test_long_output_keeps_both_ends(box):
    output = box.run("seq 1 200000")
    assert output.text.startswith("1\n2\n")
    assert output.text.endswith("\n200000\n")
    assert output.removed > 1_000_000
    assert len(output.text) < 2 * KEEP + 100


def test_a_timeout_stops_the_command_and_keeps_its_output(box):
    output = box.run("echo started; sleep 60", timeout=2)
    assert (output.text, output.timed_out) == ("started\n", True)
    assert output.seconds < 15
    assert "sleep" not in box.run("ps -eo args 2>/dev/null || cat /proc/[0-9]*/cmdline | tr '\\0' ' '").text.replace("sleep 60 2>", "")


def test_endless_output_does_not_kill_the_pod(box):
    output = box.run("yes", timeout=30)
    assert output.exit_code != 0
    assert box.run("echo still here").text == "still here\n"


def test_using_too_much_memory_ends_only_that_pod(tunnel, box):
    with claim(tunnel) as victim, pytest.raises(SandboxDied):
        victim.run("python -c 'x = bytearray(3 << 30); print(len(x))'", timeout=60)
        victim.run("true")
    assert box.run("echo fine").text == "fine\n"


def test_an_agent_works_in_a_real_pod_and_the_pod_is_deleted(tunnel):
    model = FakeModel(
        calls(("files", {"action": "write", "path": "n.txt", "content": "4\n5\n"})),
        calls(("run_python", {"code": "print(sum(int(line) for line in open('n.txt')))"})),
        says("9"),
    )
    with claim(tunnel) as sandbox:
        result = solve("add the numbers", model, sandbox)
    assert (result.stop, result.answer) == (Stop.FINAL, "9")
    assert model.seen[2][-1]["content"] == "9\n[exit code 0]"
    kubectl("wait", f"pod/{sandbox.pod}", "-n", NAMESPACE, "--for=delete", "--timeout=60s")


def test_two_agents_at_once_do_not_see_each_other(tunnel):
    def leave_a_note(text):
        with claim(tunnel) as sandbox:
            return sandbox.run(f"echo {text} >> note; sleep 1; cat note").text

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(leave_a_note, ["one", "two"])) == ["one\n", "two\n"]
