import csv
import io
import re

from checking import ORIGINAL, read, says

paid = {}
for row in csv.DictReader((ORIGINAL / "payments.csv").open()):
    number = int(re.findall(r"\d+", row["reference"])[-1])
    paid[number] = paid.get(number, 0) + float(row["amount"])
missing = {}
for row in csv.DictReader((ORIGINAL / "invoices.csv").open()):
    left = float(row["amount"]) - paid.get(int(row["invoice"][-3:]), 0)
    if left > 0.005:
        missing[row["invoice"]] = left
given = list(csv.DictReader(io.StringIO(read("open.csv"))))
assert [row["invoice"] for row in given] == list(missing), "these are not the open invoices, or in another order"
assert all(abs(float(row["missing"]) - missing[row["invoice"]]) < 0.011 for row in given), "a missing amount is wrong"
says(round(sum(missing.values()), 2), within=0.02)
