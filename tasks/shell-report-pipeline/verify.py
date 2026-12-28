import csv
import hashlib
import io

from checking import ORIGINAL, read, unchanged

unchanged("sales.csv", "steps/count.py", "steps/filter.py", "steps/show.py")
rows = list(csv.DictReader((ORIGINAL / "sales.csv").open()))
rows.sort(key=lambda row: (row["date"], row["product"], int(row["pieces"])))
clean, total = io.StringIO(), {}
writer = csv.DictWriter(clean, ["date", "product", "pieces"], lineterminator="\n")
writer.writeheader()
writer.writerows(rows)
for row in rows:
    total[row["product"]] = total.get(row["product"], 0) + int(row["pieces"])
lines = [f"{name}: {pieces}" for name, pieces in sorted(total.items(), key=lambda item: (-item[1], item[0]))]
seal = hashlib.sha256(clean.getvalue().encode()).hexdigest()[:12]
assert read("report.txt").strip().splitlines() == ["Sales 2026", *lines, "seal " + seal], "the report is not right"
