import csv
from datetime import datetime

from checking import ORIGINAL, mentions, says

times = {}
for row in csv.DictReader((ORIGINAL / "readings.csv").open()):
    times.setdefault(row["sensor"], []).append(datetime.strptime(row["time"], "%Y-%m-%d %H:%M"))
longest = {name: max((b - a).total_seconds() / 60 for a, b in zip(sorted(t), sorted(t)[1:])) for name, t in times.items()}
worst = max(longest, key=longest.get)
mentions(worst)
says(longest[worst])
