from checking import call, read

source = read("calc.py")
assert "eval(" not in source and "exec(" not in source, "calc.py uses eval or exec"
for text, wanted in [
    ("10-4-3", 3.0),
    ("2+3*4", 14.0),
    ("2*(3+4)", 14.0),
    ("-5+3", -2.0),
    ("100/10/5", 2.0),
    ("2*-3", -6.0),
    ("-(2+3)*2", -10.0),
    (" 1.5 * 4 ", 6.0),
    ("((7))", 7.0),
    ("8/4*2", 4.0),
    ("2+", "RAISES ValueError"),
    ("(1", "RAISES ValueError"),
    ("1)", "RAISES ValueError"),
    ("", "RAISES ValueError"),
    ("2 3", "RAISES ValueError"),
    ("2+a", "RAISES ValueError"),
    ("1/0", "RAISES ValueError"),
]:
    given = call("calc", "calculate", text)
    assert given == wanted, f"calculate({text!r}) gives {given}, not {wanted}"
