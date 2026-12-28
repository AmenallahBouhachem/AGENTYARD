import csv

from checking import ANSWER, ORIGINAL, says

rows = list(csv.DictReader((ORIGINAL / "meter.csv").open()))
used = {}
for now, later in zip(rows, rows[1:]):
    day = now["time"][:10]
    used[day] = used.get(day, 0) + (int(later["reading"]) - int(now["reading"])) % 100000
best = max(used, key=used.get)
assert best in ANSWER, f"the answer does not name {best}"
says(used[best])
