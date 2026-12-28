from agentyard.report import table


def row(task, passed, **more):
    return {
        "task": task,
        "category": "data",
        "passed": passed,
        "tokens": 1000,
        "seconds": 10.0,
        "model": "C:/models/small.gguf",
        "stop": "final",
    } | more


def test_the_table_shows_the_rate_with_its_interval_and_the_cost():
    text = table({"first": ([row("a", True), row("a", True), row("b", False, tokens=3000, seconds=30.0)], 2)})
    line = next(line for line in text.splitlines() if "small" in line)
    assert "50%" in line  # each task counts once
    assert "0% to 100%" in line
    assert "2,000" in line
    assert "| 2 |" in line  # our own errors are shown, not hidden


def test_the_tasks_are_listed_with_how_often_they_were_solved():
    text = table({"first": ([row("a", True), row("a", False), row("b", False)], 0)})
    assert "| a | 1/2 |" in text
    assert "| b | 0/1 |" in text
