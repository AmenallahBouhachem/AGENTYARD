from checking import call

P = ["print"]
for steps, wanted in [
    ([["add", 2, "b", 1], ["add", 1, "z", 2], P, P, P], ["z (2)", "b (1)", "nothing"]),
    ([["add", 1, "b", 1], ["add", 1, "a", 2], P, P], ["b (1)", "a (2)"]),
    ([["add", 1, "a", 1], ["add", 1, "a", 2], P, P], ["a (1)", "a (2)"]),
    ([["add", 1, "a", 1], ["cancel", "a"], P], ["nothing"]),
    ([["add", 1, "a", 1], ["add", 1, "b", 1], ["add", 2, "c", 1], ["cancel", "a"], ["cancel", "b"], P], ["c (1)"]),
    ([["add", 1, "a", 1], ["cancel", "a"], ["add", 1, "a", 7], P, P], ["a (7)", "nothing"]),
    ([["cancel", "x"], ["add", 3, "x", 4], P], ["x (4)"]),
    ([P], ["nothing"]),
]:
    given = call("printing.server", "serve", steps)
    assert given == wanted, f"serve({steps}) gives {given}"
