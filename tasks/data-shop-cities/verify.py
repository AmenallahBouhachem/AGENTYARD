import csv
import json

from checking import ORIGINAL, mentions, says

city = {c["id"]: c["city"] for c in json.loads((ORIGINAL / "customers.json").read_text())}
total = {}
for row in csv.DictReader((ORIGINAL / "orders.csv").open()):
    if row["status"].strip().lower() == "paid" and int(row["customer_id"]) in city:
        place = city[int(row["customer_id"])]
        total[place] = total.get(place, 0) + float(row["amount"])
best = max(total, key=total.get)
mentions(best)
says(round(total[best], 2))
