from checking import call

for start, count, wanted in [
    ("2026-01-31", 4, ["2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31"]),
    ("2028-01-30", 2, ["2028-02-29", "2028-03-30"]),
    ("2026-11-15", 3, ["2026-12-15", "2027-01-15", "2027-02-15"]),
    ("2026-12-31", 2, ["2027-01-31", "2027-02-28"]),
    ("2026-05-05", 0, []),
]:
    given = call("billing", "due_dates", start, count)
    assert given == wanted, f"due_dates({start!r}, {count}) gives {given}"
