import re

from checking import ORIGINAL, read_json

wanted = {}
for line in (ORIGINAL / "access.log").read_text().splitlines():
    minute, status = re.search(r"\[[^:]+:(\d\d:\d\d):.*?\] \"[^\"]*\" (\d{3}) ", line).groups()
    if status[0] == "5":
        wanted[minute] = wanted.get(minute, 0) + 1
given = read_json("errors.json")
assert set(given) == set(wanted), "the minutes are not the right ones"
assert given == wanted, "a count is wrong"
