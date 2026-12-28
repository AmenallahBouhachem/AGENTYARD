from checking import read

WANTED = [
    "HOST=shop.example",
    "LEVEL=warning",
    "LOGS=/srv/intern/logs/debug",
    "NAME=main",
    "PORT=8080",
    "ROOT=/srv/intern",
    "TEAM=blue",
    "URL=http://intern:8080/",
]
given = [line.strip() for line in read("final.txt").splitlines() if line.strip()]
assert given == WANTED, f"wrong: {[line for line in given if line not in WANTED] or 'the order or a missing line'}"
