import csv
from statistics import median

from checking import ORIGINAL, mentions, says

marks = {}
for row in csv.DictReader((ORIGINAL / "marks.csv").open()):
    if row["mark"].lower() not in ("", "abs"):
        marks.setdefault((row["class"], row["term"]), []).append(float(row["mark"].replace(",", ".")))
gain = {name: median(marks[name, "2"]) - median(marks[name, "1"]) for name, term in marks if term == "1"}
best = max(gain, key=gain.get)
mentions(best)
says(median(marks[best, "2"]), within=0.051)
