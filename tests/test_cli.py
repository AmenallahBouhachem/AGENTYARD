import pytest

from agentyard import cli
from agentyard.doctor import Result


@pytest.mark.parametrize(
    "command",
    [
        [],
        ["doctor"],
        ["exec"],
        ["run"],
        ["tasks"],
        ["eval"],
        ["report"],
        ["judge"],
        ["label"],
        ["agreement"],
        ["gate"],
        ["bench"],
        ["merge"],
    ],
)
def test_every_command_explains_itself(command, capsys):
    with pytest.raises(SystemExit) as end:
        cli.main([*command, "--help"])
    assert end.value.code == 0
    assert "usage" in capsys.readouterr().out


def test_no_evaluation_on_a_cluster_that_does_not_isolate(monkeypatch, capsys):
    monkeypatch.setattr(cli.doctor, "examine", lambda: [Result("network policy", False, "everything is open")])
    monkeypatch.setattr(cli.runner, "run", lambda *_: pytest.fail("it must not start"))
    assert cli.main(["eval", "--name", "x", "--model", "minicpm5"]) == 1
    assert "everything is open" in capsys.readouterr().err
