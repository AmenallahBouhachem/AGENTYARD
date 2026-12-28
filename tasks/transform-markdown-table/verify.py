import csv
import io

from checking import read

rows = list(csv.reader(io.StringIO(read("suppliers.csv"))))
wanted = [
    ["Name", "City", "Pays | gets", "Notes"],
    ["Olive & Co", "Sfax", "1,250", 'says "call first"'],
    ["Dates|Figs", "Tozeur", "-300", ""],
    ["Ben Ali, Sons", "Tunis", "0", "new, since May"],
]
rows = [row for row in rows if row]
assert len(rows) == len(wanted), f"{len(rows)} lines instead of {len(wanted)}"
for given, right in zip(rows, wanted):
    assert given == right, f"{given} should be {right}"
