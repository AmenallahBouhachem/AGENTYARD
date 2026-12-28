from checking import call

for title, limit, wanted in [
    ("Hello World", 30, "hello-world"),
    ("  Hello,   World!  ", 30, "hello-world"),
    ("one two three", 7, "one-two"),
    ("one two three", 6, "one"),
    ("one two three", 13, "one-two-three"),
    ("one two three", 12, "one-two"),
    ("", 30, ""),
    ("!!!", 30, ""),
]:
    given = call("slug", "slug", title, limit=limit)
    assert given == wanted, f"slug({title!r}, limit={limit}) gives {given!r}"
