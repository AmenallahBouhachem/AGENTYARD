import csv
import io

from checking import ORIGINAL, read, says

old = {}
for line in (ORIGINAL / "old.txt").read_text().splitlines()[1:]:
    name, price = line.split(" | ")
    old[name] = float(price.removesuffix(" EUR").replace(".", "").replace(",", "."))
rows = []
for row in csv.DictReader((ORIGINAL / "new.csv").open()):
    if row["id"] in old and float(row["price"]) > old[row["id"]] * 1.1 + 1e-9:
        rows.append((row["id"], round(100 * (float(row["price"]) / old[row["id"]] - 1), 1)))
rows.sort(key=lambda row: (-row[1], row[0]))
given = [(row["product"], float(row["percent"])) for row in csv.DictReader(io.StringIO(read("increases.csv")))]
assert {name for name, _ in given} == {name for name, _ in rows}, "these are not the right products"
assert all(abs(a - b) < 0.051 for (_, a), (_, b) in zip(sorted(given), sorted(rows))), "a percentage is wrong"
assert [name for name, _ in given] == [name for name, _ in rows], "the order is wrong"
says(len(rows))
