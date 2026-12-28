import csv

from checking import ORIGINAL, says

rates = list(csv.DictReader((ORIGINAL / "rates.csv").open()))
total = 0
for payment in csv.DictReader((ORIGINAL / "payments.csv").open()):
    known = [r for r in rates if r["currency"] == payment["currency"] and r["date"] <= payment["date"]]
    total += float(payment["amount"]) * (float(max(known, key=lambda r: r["date"])["tnd"]) if known else 1)
says(total, within=0.02)
