import csv
import json

total = {}
for row in csv.DictReader(open("build/clean.csv")):
    total[row["product"]] = total.get(row["product"], 0) + int(row["pieces"])
json.dump(total, open("build/totals.json", "w"), sort_keys=True)
