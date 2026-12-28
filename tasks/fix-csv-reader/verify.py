from checking import call, read

assert "import csv" not in read("reader.py") and "from csv" not in read("reader.py"), "reader.py imports csv"
for line, wanted in [
    ("a,b,c", ["a", "b", "c"]),
    ('1,"Ben Ali, Sami",Tunis', ["1", "Ben Ali, Sami", "Tunis"]),
    ('"say ""hi""",x', ['say "hi"', "x"]),
    ('"",,"a"', ["", "", "a"]),
    ('""""', ['"']),
    ("last,", ["last", ""]),
    (" a , b ", [" a ", " b "]),
    ('x,"a,""b"",c"\n', ["x", 'a,"b",c']),
]:
    given = call("reader", "split_line", line)
    assert given == wanted, f"split_line({line!r}) gives {given}"
