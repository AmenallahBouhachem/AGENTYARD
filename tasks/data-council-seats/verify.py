import csv

from checking import ORIGINAL, read_json

votes = {}
for row in csv.DictReader((ORIGINAL / "votes.csv").open()):
    if row["party"] != "invalid":
        votes[row["party"]] = votes.get(row["party"], 0) + int(row["votes"])
seats = dict.fromkeys(votes, 0)
inside = [party for party in votes if votes[party] >= 0.05 * sum(votes.values())]
for _ in range(31):
    seats[max(inside, key=lambda party: votes[party] / (seats[party] + 1))] += 1
given = read_json("seats.json")
assert given == seats, f"the seats are {given}"
