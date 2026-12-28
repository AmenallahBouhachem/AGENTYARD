import csv
import json

from checking import ORIGINAL, read_json

stock = json.loads((ORIGINAL / "stock.json").read_text())
moves = list(csv.DictReader((ORIGINAL / "movements.csv").open()))
wanted = {}
for day in sorted({move["date"] for move in moves}):
    for move in moves:
        if move["date"] == day:
            stock[move["item"]] += int(move["quantity"]) * (1 if move["direction"] == "in" else -1)
    for item, left in stock.items():
        if left < 0:
            wanted.setdefault(item, day)
given = read_json("below_zero.json")
assert set(given) == set(wanted), f"the items are {sorted(given)}"
assert given == wanted, "a date is wrong"
