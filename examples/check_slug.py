from slug import slug

assert slug("Hello World") == "hello-world"
assert slug("  Hello,   World!  ") == "hello-world"
assert slug("one two three", limit=7) == "one-two"
assert slug("one two three", limit=6) == "one"
assert slug("") == ""
print("all checks passed")
