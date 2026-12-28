from agentyard.evals.gate import Verdict, decide


def rows(passes, attempts=3, tokens=1000, errors=0):
    """15 tasks; `passes` of them are always solved."""
    good = [{"task": f"t{t:02}", "passed": t < passes, "tokens": tokens, "error": False} for t in range(15) for _ in range(attempts)]
    return good + [{"task": "t00", "passed": False, "tokens": 0, "error": True}] * errors


def test_no_change_is_green():
    assert decide(rows(9, 10), rows(9)).verdict is Verdict.GREEN


def test_a_clear_drop_is_red_and_the_lost_tasks_are_named():
    decision = decide(rows(12, 10), rows(6))
    assert decision.verdict is Verdict.RED
    assert "-40" in decision.reason
    assert decision.lost == [f"t{n:02}" for n in range(6, 12)]


def test_one_lost_task_is_not_enough_evidence():
    decision = decide(rows(9, 10), rows(8))
    assert decision.verdict is Verdict.GREEN


def test_an_improvement_is_green():
    assert decide(rows(6, 10), rows(12)).verdict is Verdict.GREEN


def test_using_many_more_tokens_is_red():
    assert decide(rows(9, 10), rows(9, tokens=1290)).verdict is Verdict.GREEN
    decision = decide(rows(9, 10), rows(9, tokens=1400))
    assert decision.verdict is Verdict.RED
    assert "40% more tokens" in decision.reason


def test_our_own_errors_are_neither_a_pass_nor_a_fail():
    assert decide(rows(9, 10), rows(9, errors=2)).verdict is Verdict.GREEN
    assert decide(rows(9, 10), rows(9, errors=10)).verdict is Verdict.INCONCLUSIVE
    assert decide(rows(9, 10), rows(9)[:20]).verdict is Verdict.INCONCLUSIVE  # whole tasks are missing
