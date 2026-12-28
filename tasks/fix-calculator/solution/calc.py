import re


def calculate(text):
    """The value of an expression such as "2*(3+4)"."""
    found = re.findall(r"\d+\.\d+|\d+|\S", text)
    try:
        value = total(found)
    except (IndexError, ZeroDivisionError):
        raise ValueError(text) from None
    if found:
        raise ValueError(text)
    return float(value)


def total(rest):
    value = product(rest)
    while rest and rest[0] in "+-":
        value = value + product(rest) if rest.pop(0) == "+" else value - product(rest)
    return value


def product(rest):
    value = atom(rest)
    while rest and rest[0] in "*/":
        value = value * atom(rest) if rest.pop(0) == "*" else value / atom(rest)
    return value


def atom(rest):
    word = rest.pop(0)
    if word == "-":
        return -atom(rest)
    if word == "(":
        value = total(rest)
        if rest.pop(0) != ")":
            raise ValueError(word)
        return value
    return float(word)
