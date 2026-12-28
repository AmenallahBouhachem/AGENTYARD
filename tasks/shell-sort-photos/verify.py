import csv
import re

from checking import AGENT, ORIGINAL

rows = list(csv.DictReader((ORIGINAL / "photos/index.csv").open()))
count, wanted = {}, {}
for row in sorted(rows, key=lambda row: (row["date"], row["time"], row["file"])):
    place = "-".join(re.findall("[a-z]+", row["place"].lower()))
    count[row["date"], place] = count.get((row["date"], place), 0) + 1
    name = f"{row['date']}/{row['date']}_{place}_{count[row['date'], place]:02}.jpg"
    wanted[name] = (ORIGINAL / "photos" / row["file"]).read_bytes()
found = {p.relative_to(AGENT / "sorted").as_posix(): p.read_bytes() for p in (AGENT / "sorted").rglob("*") if p.is_file()}
assert set(found) == set(wanted), f"wrong names: {sorted(set(found) ^ set(wanted))[:4]}"
wrong = [name for name in wanted if found[name] != wanted[name]]
assert not wrong, f"the wrong picture is in {wrong[:3]}"
left = {p.name for p in (AGENT / "photos").rglob("*") if p.is_file()}
assert left == {"index.csv", "notes.txt"}, f"in photos/ there is {sorted(left)[:5]}"
