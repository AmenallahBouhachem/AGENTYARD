from checking import call

for text, width, wanted in [
    ("Two bags of dates from Tozeur, one bottle of olive oil", 20, ["Two bags of dates", "from Tozeur, one", "bottle of olive oil"]),
    ("aa bb cc", 5, ["aa bb", "cc"]),
    ("aa bb cc", 4, ["aa", "bb", "cc"]),
    ("a   b", 10, ["a b"]),
    ("", 10, []),
    ("   ", 10, []),
    ("abcdefghij", 4, ["abcd", "efgh", "ij"]),
    ("x abcdefgh y", 4, ["x", "abcd", "efgh", "y"]),
    ("x abcdefghi y", 4, ["x", "abcd", "efgh", "i y"]),
]:
    given = call("receipt", "wrap", text, width)
    assert given == wanted, f"wrap({text!r}, {width}) gives {given}"
