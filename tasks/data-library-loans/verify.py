import csv
from datetime import date, timedelta

from checking import ANSWER, ORIGINAL, says

loans = list(csv.DictReader((ORIGINAL / "loans.csv").open()))
days = [(date(2026, 3, 1) + timedelta(days=n)).isoformat() for n in range(122)]
out = {day: sum(row["borrowed"] <= day and (not row["returned"] or day < row["returned"]) for row in loans) for day in days}
most = max(out.values())
first = min(day for day in days if out[day] == most)
assert first in ANSWER, f"the answer does not name {first}"
says(most)
