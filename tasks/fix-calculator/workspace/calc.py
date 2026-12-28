import re


def tokens(text):
    return re.findall(r"\d+|[-+*/()]", text)


def calculate(text):
    """The value of an expression such as "2*(3+4)"."""
    value, rest = expression(tokens(text))
    return float(value)


def expression(rest):
    value, rest = atom(rest)
    if rest and rest[0] in "+-*/":
        sign = rest[0]
        right, rest = expression(rest[1:])
        if sign == "+":
            value = value + right
        elif sign == "-":
            value = value - right
        elif sign == "*":
            value = value * right
        else:
            value = value / right
    return value, rest


def atom(rest):
    if rest[0] == "(":
        value, rest = expression(rest[1:])
        return value, rest[1:]
    return int(rest[0]), rest[1:]
