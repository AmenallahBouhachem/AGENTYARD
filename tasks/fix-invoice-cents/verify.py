from decimal import ROUND_HALF_UP, Decimal

from checking import call

CENT = Decimal("0.01")
for lines, tax in [
    ([[3, "1.115"], [1, "2.675"]], "19"),
    ([[1, "1.005"]], "0"),
    ([[1, "10"]], "7"),
    ([], "19"),
    ([[7, "0.335"], [2, "14.125"], [1, "0.045"]], "13"),
    ([[1000, "0.0005"], [3, "33.335"]], "7.5"),
]:
    lines_sum = sum((Decimal(q) * Decimal(p)).quantize(CENT, ROUND_HALF_UP) for q, p in lines) + Decimal(0)
    wanted = f"{(lines_sum * (1 + Decimal(tax) / 100)).quantize(CENT, ROUND_HALF_UP):.2f}"
    given = call("invoice", "total", lines, tax)
    assert given == wanted, f"total({lines}, {tax!r}) gives {given!r}, the accountant says {wanted}"
