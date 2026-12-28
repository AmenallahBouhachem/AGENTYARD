from checking import ORIGINAL, read_json, says

wanted = []
for line in (ORIGINAL / "bank.txt").read_text().splitlines():
    if line[0] == "T":
        amount = int(line[34:46]) * (1 if line[46] == "C" else -1)
        wanted.append({"number": int(line[1:6]), "date": f"{line[6:10]}-{line[10:12]}-{line[12:14]}", "name": line[14:34].strip(), "amount": amount / 1000})
given = read_json("payments.json")
assert len(given) == len(wanted), f"{len(given)} payments instead of {len(wanted)}"
for one, right in zip(given, wanted):
    assert {k: one.get(k) for k in ("number", "date", "name")} == {k: right[k] for k in ("number", "date", "name")}, f"{one} should be {right}"
    assert abs(one["amount"] - right["amount"]) < 1e-6, f"{one} should be {right}"
says(sum(payment["amount"] for payment in wanted), within=0.0011)
