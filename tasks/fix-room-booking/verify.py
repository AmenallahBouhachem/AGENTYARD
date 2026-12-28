from checking import call

for requests, wanted in [
    ([["blue", 540, 600], ["blue", 600, 660], ["green", 540, 600], ["blue", 500, 700]], [True, True, True, False]),
    ([["a", 100, 200], ["a", 120, 130], ["a", 50, 100], ["a", 199, 300]], [True, False, True, False]),
    ([["a", 100, 100], ["a", 200, 100], ["a", 100, 200]], [False, False, True]),
    ([["a", 100, 200], ["a", 100, 200], ["b", 100, 200]], [True, False, True]),
]:
    given = call("booking.planner", "plan", requests)
    assert given == wanted, f"plan({requests}) gives {given}"
