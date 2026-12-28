from checking import run

for words, wanted in [
    (["20", "C", "F"], "68.0 F"),
    (["-40", "C", "F"], "-40.0 F"),
    (["98.6", "f", "c"], "37.0 C"),
    (["0", "K", "C"], "-273.1 C|-273.2 C"),
    (["25", "C", "k"], "298.1 K|298.2 K"),
    (["-459.67", "F", "K"], "0.0 K|-0.0 K"),
    (["36.6", "C", "C"], "36.6 C"),
    (["1e2", "C", "F"], "212.0 F"),
]:
    done = run("python", "convert.py", *words)
    assert done.stdout.strip() in wanted.split("|") and done.returncode == 0, f"{' '.join(words)} prints {done.stdout.strip()!r}, code {done.returncode}"
for words in (["-300", "C", "F"], ["-1", "K", "C"], ["abc", "C", "F"], ["20", "C", "X"], ["20", "C"], [], ["nan", "C", "F"], ["-460", "F", "K"]):
    done = run("python", "convert.py", *words)
    assert done.returncode == 2 and not done.stdout, f"{' '.join(words)!r} ends with code {done.returncode} and prints {done.stdout.strip()!r}"
    assert done.stderr.startswith("error:"), f"{' '.join(words)!r} gives the message {done.stderr[-100:]!r}"
