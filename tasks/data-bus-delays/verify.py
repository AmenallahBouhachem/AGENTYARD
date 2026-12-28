import json

from checking import ANSWER, ORIGINAL, says

delays = {}
for line in (ORIGINAL / "arrivals.jsonl").read_text().splitlines():
    trip = json.loads(line)
    if trip["actual"]:
        planned, actual = ([int(part) for part in time.split(":")] for time in (trip["planned"][-5:], trip["actual"]))
        delay = (actual[0] - planned[0]) * 60 + actual[1] - planned[1]
        delays.setdefault(trip["line"], []).append((delay + 720) % 1440 - 720)
average = {line: sum(found) / len(found) for line, found in delays.items()}
worst = max(average, key=average.get)
assert worst in ANSWER.replace("*", " ").replace(":", " ").replace(",", " ").replace(".", " ").split(), f"the answer does not name line {worst}"
says(average[worst], within=0.0051)
