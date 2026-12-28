from decimal import ROUND_HALF_UP, Decimal


def cents(amount):
    return amount.quantize(Decimal("0.01"), ROUND_HALF_UP)


def total(lines, tax):
    """`lines` holds [quantity, unit price] pairs. `tax` is a percentage. Returns the amount to pay."""
    amount = sum((cents(quantity * Decimal(price)) for quantity, price in lines), Decimal(0))
    return f"{cents(amount * (1 + Decimal(tax) / 100)):.2f}"
