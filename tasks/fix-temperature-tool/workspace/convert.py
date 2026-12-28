import sys


def to_celsius(value, unit):
    if unit == "F":
        return value - 32 * 5 / 9
    if unit == "K":
        return value + 273.15
    return value


def from_celsius(value, unit):
    if unit == "F":
        return value * 9 / 5 + 32
    if unit == "K":
        return value - 273.15
    return value


if __name__ == "__main__":
    text, source, target = sys.argv[1:]
    if not text.replace(".", "").isdigit():
        print("error: not a number")
        sys.exit(1)
    print(from_celsius(to_celsius(int(text), source), target), target)
