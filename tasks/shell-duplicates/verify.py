import os

from checking import AGENT, ORIGINAL, read

first, links, saved = {}, {}, 0
for path in sorted((ORIGINAL / "files").rglob("*"), key=lambda p: p.relative_to(ORIGINAL).as_posix().encode()):
    if path.is_file() and (content := path.read_bytes()):
        name = path.relative_to(ORIGINAL).as_posix()
        if content in first:
            links[name] = first[content]
            saved += len(content)
        else:
            first[content] = name
for path in (ORIGINAL / "files").rglob("*"):
    if not path.is_file():
        continue
    name = path.relative_to(ORIGINAL).as_posix()
    now = AGENT / name
    assert now.is_symlink() == (name in links), f"{name} should {'be' if name in links else 'not be'} a link"
    if name in links:
        assert not os.readlink(now).startswith("/"), f"the link {name} is not relative"
        assert now.resolve() == (AGENT / links[name]).resolve(), f"{name} should point to {links[name]}"
    assert now.read_bytes() == path.read_bytes(), f"the content of {name} changed"
assert read("saved.txt").split() == [str(len(links)), str(saved)], f"saved.txt says {read('saved.txt').strip()!r}"
