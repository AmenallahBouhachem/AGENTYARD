import math
import sys

ZERO = -273.15


def convert(text, source, target):
    value, source, target = float(text), source.upper(), target.upper()
    if not math.isfinite(value) or {source, target} - {"C", "F", "K"}:
        raise ValueError("give a number and two of the scales C, F and K")
    celsius = {"C": value, "F": (value - 32) * 5 / 9, "K": value + ZERO}[source]
    if celsius < ZERO - 1e-9:
        raise ValueError("this is below absolute zero")
    result = {"C": celsius, "F": celsius * 9 / 5 + 32, "K": celsius - ZERO}[target]
    return f"{round(result, 1) + 0.0:.1f} {target}"


if __name__ == "__main__":
    try:
        if len(sys.argv) != 4:
            raise ValueError("use it like this: convert.py 20 C F")
        print(convert(*sys.argv[1:]))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)
