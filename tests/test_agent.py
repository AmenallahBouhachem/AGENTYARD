import pytest
from fakes import FakeModel, FakeSandbox, calls, says

from agentyard.agent import Limits, Stop, solve
from agentyard.model import ContextFull, ModelError, OutOfTime
from agentyard.sandbox import Output, SandboxDied, SandboxError

LOOK = calls(("shell", {"command": "ls"}))


def test_a_tool_call_and_then_an_answer():
    model, sandbox = FakeModel(LOOK, says("two files")), FakeSandbox(Output("a\nb\n", 0, False, 0.2))
    result = solve("what is here?", model, sandbox)
    assert (result.stop, result.answer, result.steps) == (Stop.FINAL, "two files", 2)
    assert (result.tokens_in, result.tokens_out, result.model) == (200, 20, "fake")
    assert sandbox.commands == ["ls"]
    assert model.seen[1][-1] == {"role": "tool", "tool_call_id": "call-0", "content": "a\nb\n[exit code 0]"}


def test_history_only_grows_and_replies_are_kept_as_they_came():
    model = FakeModel(LOOK, LOOK, says("done"))
    solve("go", model, FakeSandbox())
    for earlier, later in zip(model.seen, model.seen[1:], strict=False):
        assert later[: len(earlier)] == earlier
    assert model.seen[1][-2] == LOOK.message


def test_every_call_of_a_reply_gets_its_own_answer():
    model = FakeModel(calls(("shell", {"command": "one"}), ("nonsense", {}), ("shell", "{broken")), says("done"))
    solve("go", model, FakeSandbox())
    answers = model.seen[1][-3:]
    assert [a["tool_call_id"] for a in answers] == ["call-0", "call-1", "call-2"]
    assert "no tool called nonsense" in answers[1]["content"]
    assert "not valid JSON" in answers[2]["content"]


@pytest.mark.parametrize(
    ("stop", "replies", "outputs", "limits"),
    [
        (Stop.STEP_LIMIT, [LOOK], [], Limits(steps=3)),
        (Stop.TOKEN_LIMIT, [LOOK], [], Limits(tokens=250)),
        (Stop.TOKEN_LIMIT, [LOOK], [], Limits(written=25)),
        (Stop.TOKEN_LIMIT, [says("cut o", finish="length")], [], Limits(written=10)),
        (Stop.TIME_LIMIT, [LOOK], [], Limits(seconds=0)),
        (Stop.TIME_LIMIT, [OutOfTime("slow")], [], Limits()),
        (Stop.LENGTH, [says("cut o", finish="length")], [], Limits()),
        (Stop.LENGTH, [ContextFull("too long")], [], Limits()),
        (Stop.MODEL_ERROR, [ModelError("down")], [], Limits()),
        (Stop.SANDBOX_KILLED, [LOOK], [SandboxDied("OOMKilled")], Limits()),
        (Stop.SANDBOX_ERROR, [LOOK], [SandboxError("no route")], Limits()),
    ],
)
def test_every_reason_to_stop(stop, replies, outputs, limits):
    result = solve("go", FakeModel(*replies), FakeSandbox(*outputs), limits)
    assert result.stop is stop
    assert result.steps <= 3


def test_the_model_is_told_how_much_it_may_still_write():
    model = FakeModel(LOOK, LOOK, says("done"))
    solve("go", model, FakeSandbox(), Limits(written=50))
    assert model.room == [50, 40, 30]


def test_a_cut_off_reply_never_runs_its_tool_call():
    sandbox = FakeSandbox()
    result = solve("go", FakeModel(calls(("shell", {"command": "rm -rf"}), finish="length")), sandbox)
    assert (result.stop, sandbox.commands) == (Stop.LENGTH, [])


def test_the_log_tells_the_whole_story():
    events = []
    solve("go", FakeModel(LOOK, says("done")), FakeSandbox(), log=events.append)
    assert [e["event"] for e in events] == ["start", "reply", "tool", "reply", "end"]
    assert events[2]["name"] == "shell"
    assert events[-1]["stop"] == "final"
