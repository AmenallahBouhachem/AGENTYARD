import csv
import json

from checking import ORIGINAL, says

UNITS = {"g": 1, "kg": 1000, "ml": 1, "l": 1000, "pieces": 1}


def amount(text):
    number, unit = text.split()
    return float(number) * UNITS[unit]


price = {row["ingredient"]: float(row["price"]) / amount(row["pack"]) for row in csv.DictReader((ORIGINAL / "prices.csv").open())}
recipes = json.loads((ORIGINAL / "recipes.json").read_text())


def cost(name):
    return sum(cost(n["recipe"]) * n["times"] if "recipe" in n else price[n["item"]] * amount(n["amount"]) for n in recipes[name]["needs"])


says(cost("date cake"), within=0.0051)
says(cost("date cake") / recipes["date cake"]["serves"], within=0.0051)
