"""Does the real judge accept the reference reports, and does it notice one planted error in each? Needs the judge from models/judge.toml."""

import pytest

from agentyard.evals import tasks
from agentyard.evals.judge import judge
from agentyard.model import Model, request_options

pytestmark = pytest.mark.judge
NOT_SAVED = """**2. Orders are not saved in `add_order` (serious).** There is no `db.commit()`. The function returns an order number, \
but if the program stops or restarts, the order is gone. Put the insert into `with db:`, or call `db.commit()` after it."""
ERRORS = {  # what to replace, by what, and the point of the rubric that must then fail
    "open-code-review": (NOT_SAVED, "", 3),
    "open-data-quality": ("**Missing weights: 7 rows.**", "**Missing weights: 17 rows.**", 2),
    "open-incident-summary": ("from about 22:11 to 22:48", "from about 21:58 to 22:48", 1),
    "open-phone-offers": ("| Max | 540.00 dinars |", "| Max | 450.00 dinars |", 3),
    "open-sales-report": ("**55,553 dinars**", "**65,553 dinars**", 1),
}


@pytest.fixture(scope="module")
def model():
    return Model("http://127.0.0.1:8080/v1", options=request_options("judge"))


@pytest.mark.parametrize("task", tasks.load(only=list(ERRORS)), ids=lambda task: task.id)
def test_the_judge_tells_a_right_report_from_a_wrong_one(model, task):
    report = (tasks.FOLDER / task.id / "solution" / "report.md").read_text(encoding="utf-8")
    old, new, point = ERRORS[task.id]
    assert report.count(old) == 1
    assert judge(model, task, report).verdicts == ["yes"] * len(task.rubric)
    assert judge(model, task, report.replace(old, new)).verdicts[point - 1] == "no"
