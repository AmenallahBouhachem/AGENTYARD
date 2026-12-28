from slug import slug

assert slug("Hello World") == "hello-world"
assert slug("  Hello,   World!  ") == "hello-world"
assert slug("one two three", limit=7) == "one-two"
print("all checks passed")
