import csv
import json

from checking import ORIGINAL, read_json

staff = {row["employee"]: row for row in csv.DictReader((ORIGINAL / "staff.csv").open())}
pay = {}
for entry in json.loads((ORIGINAL / "hours.json").read_text()):
    person, worked = staff[entry["employee"]], sum(entry["days"])
    pay[person["department"]] = pay.get(person["department"], 0) + float(person["wage"]) * (worked + max(0, worked - 40) / 2)
given = read_json("pay.json")
assert set(given) == set(pay), f"the departments are {sorted(given)}"
wrong = [name for name in pay if abs(given[name] - pay[name]) > 0.02]
assert not wrong, f"the pay is wrong for {wrong}"
