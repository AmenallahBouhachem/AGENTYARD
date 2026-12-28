from checking import read_json

WANTED = [{'version': 'Unreleased', 'date': None, 'breaking': False, 'added': ['dark mode'], 'removed': [], 'fixed': []}, {'version': '3.1.0', 'date': '2026-11-02', 'breaking': False, 'added': ['pay with a card'], 'removed': ['fax support'], 'fixed': ['wrong total when a discount is over 100 and the receipt is empty (#212)']}, {'version': '3.0.1', 'date': '2026-08-15', 'breaking': False, 'added': [], 'removed': [], 'fixed': ['crash at midnight']}, {'version': '3.0.0', 'date': '2026-07-30', 'breaking': True, 'added': ['new database, run migrate.py first'], 'removed': ['old database'], 'fixed': []}]
given = read_json("changes.json")
assert [entry.get("version") for entry in given] == [entry["version"] for entry in WANTED], "the versions are wrong"
for one, right in zip(given, WANTED):
    for name, value in right.items():
        assert one.get(name) == value and type(one.get(name)) is type(value), f"{right['version']}: {name} is {one.get(name)!r}"
    assert set(one) == set(right), f"{right['version']} has other fields: {sorted(one)}"
