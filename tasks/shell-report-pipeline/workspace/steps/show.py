import hashlib
import json
import sys

totals = json.load(open("build/totals.json"))
seal = hashlib.sha256(open("build/clean.csv", "rb").read()).hexdigest()[:12]
lines = [f"{name}: {pieces}" for name, pieces in sorted(totals.items(), key=lambda item: (-item[1], item[0]))]
print("\n".join([sys.argv[1], *lines, "seal " + seal]))
