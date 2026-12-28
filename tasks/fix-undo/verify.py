from checking import call

A, B, C, U, D, X = ["add", "a"], ["add", "b"], ["add", "c"], ["undo"], ["redo"], ["clear"]
for start, steps, wanted in [
    ([], [A, B, U], [["a"], ["a", "b"], ["a"]]),
    ([], [A, B, U, U, U], [["a"], ["a", "b"], ["a"], [], []]),
    ([], [A, U, D, D], [["a"], [], ["a"], ["a"]]),
    ([], [A, B, U, C, D, U], [["a"], ["a", "b"], ["a"], ["a", "c"], ["a", "c"], ["a"]]),
    (["x"], [A, X, U], [["x", "a"], [], ["x", "a"]]),
    (["x"], [U, D], [["x"], ["x"]]),
    ([], [A, B, C, U, U, D, C], [["a"], ["a", "b"], ["a", "b", "c"], ["a", "b"], ["a"], ["a", "b"], ["a", "b", "c"]]),
]:
    given = call("history", "run", start, steps)
    assert given == wanted, f"run({start}, {steps}) gives {given}"
