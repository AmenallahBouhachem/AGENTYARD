import gzip

from checking import AGENT, ORIGINAL, read

wanted, report = {}, []
for path in sorted((ORIGINAL / "logs").rglob("*")):
    name = path.relative_to(ORIGINAL).as_posix()
    if path.is_dir() or (path.suffix == ".log" and not path.read_bytes()):
        continue
    if path.suffix == ".log" and path.name < "2026-12-01":
        wanted[name + ".gz"] = path.read_bytes()
        report.append(f"{sum('ERROR' in line for line in path.read_text().splitlines())} {name}.gz")
    else:
        wanted[name] = path.read_bytes()
found = {p.relative_to(AGENT).as_posix(): p for p in (AGENT / "logs").rglob("*") if p.is_file()}
assert set(found) == set(wanted), f"wrong files: {sorted(set(found) ^ set(wanted))[:4]}"
for name, content in wanted.items():
    given = gzip.decompress(found[name].read_bytes()) if name.endswith(".gz") else found[name].read_bytes()
    assert given == content, f"the content of {name} is wrong"
assert read("report.txt").split("\n")[: len(report)] == report, "report.txt is wrong"
assert not read("report.txt").strip().split("\n")[len(report) :], "report.txt has too many lines"
