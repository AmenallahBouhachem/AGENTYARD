import csv

from checking import ORIGINAL, read_json

people = []
for row in csv.DictReader((ORIGINAL / "survey.csv").open()):
    named = {thing.strip().lower() for thing in row["answer"].split(";")} - {""}
    if row["city"] == "Sfax" and named:
        people.append(named)
wanted = {thing: 100 * sum(thing in named for named in people) / len(people) for thing in set().union(*people)}
given = read_json("shares.json")
assert set(given) == set(wanted), f"the things are {sorted(given)}"
wrong = [thing for thing in wanted if abs(given[thing] - wanted[thing]) > 0.051]
assert not wrong, f"wrong share for {wrong}"
