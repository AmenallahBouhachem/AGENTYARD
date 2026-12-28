import csv
import os
import sys

year = os.environ["SHOP_YEAR"]
rows = [row for row in csv.DictReader(open("sales.csv")) if row["date"].startswith(year)]
if not rows:
    sys.exit("no sales in " + year)
with open("build/clean.csv", "w", newline="") as file:
    writer = csv.DictWriter(file, ["date", "product", "pieces"], lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda row: (row["date"], row["product"], int(row["pieces"]))))
