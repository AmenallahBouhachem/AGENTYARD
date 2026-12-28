from checking import call

A, B, C, D = (["put", key, number] for number, key in enumerate("abcd"))
for capacity, steps, wanted in [
    (2, [A, B, C], [[], ["b", "c"]]),
    (2, [A, B, ["get", "a"], C], [[0], ["a", "c"]]),
    (2, [A, B, ["put", "a", 9], C, ["get", "a"], ["get", "b"]], [[9, None], ["a", "c"]]),
    (3, [A, B, C, ["get", "a"], ["get", "a"], D, ["get", "b"]], [[0, 0, None], ["a", "c", "d"]]),
    (1, [A, A, B, ["get", "x"]], [[None], ["b"]]),
]:
    given = call("cache", "replay", capacity, steps)
    assert given == wanted, f"replay({capacity}, {steps}) gives {given}"

from checking import run  # noqa: E402

two = run("python", "-c", "from cache import Cache; a = Cache(2); a.put('x', 1); print(Cache(2).get('x'))")
assert two.stdout.strip() == "None", "two caches share their entries"
