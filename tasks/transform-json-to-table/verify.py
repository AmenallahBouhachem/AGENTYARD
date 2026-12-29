import csv
import io
import json

from checking import read

WANTED = [['Tunis', '1002', 'Sami, Ben Ali', 'A-17', '{"item": "tea", "n": 2}|{"item": "mint", "n": 1}', '', 'true', 'vip|new', ''], ['Sfax', '', 'Leila "Lulu" H.', 'A-18', '', '', 'false', '', '12.5'], ['', '', 'Omar', 'A-19', '', 'call\nfirst', 'true', 'b2b', '0']]
COLUMNS = ['customer.address.city', 'customer.address.zip', 'customer.name', 'id', 'lines', 'note', 'paid', 'tags', 'total']


def tidy(cell):
    """Spaces inside the JSON do not matter, the order of the keys does."""
    return "|".join(json.dumps(json.loads(part)) if part.startswith("{") else part for part in cell.split("|"))


rows = [row for row in csv.reader(io.StringIO(read("orders.csv"), newline="")) if row]
assert rows[0] == COLUMNS, f"the columns are {rows[0]}"
assert len(rows) == 4, f"{len(rows) - 1} orders"
for given, right in zip(rows[1:], WANTED):
    for column, one, other in zip(COLUMNS, given, right):
        assert tidy(one) == other, f"order {right[COLUMNS.index('id')]}: {column} is {one!r} and not {other!r}"
