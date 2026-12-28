import csv
import io
import re

from checking import ORIGINAL, read, says

wanted = []
for row in csv.DictReader((ORIGINAL / "contacts.csv").open()):
    number = re.sub(r"\D", "", row["phone"])[-8:]
    if number not in wanted:
        wanted.append(number)
given = [row["phone"] for row in csv.DictReader(io.StringIO(read("unique.csv")))]
assert given == wanted, f"{len(given)} numbers in unique.csv instead of {len(wanted)}, or in another order"
says(len(wanted))
