def total(lines, tax):
    """`lines` holds [quantity, unit price] pairs. `tax` is a percentage. Returns the amount to pay."""
    amount = 0
    for quantity, price in lines:
        amount += quantity * float(price)
    amount = amount * (1 + float(tax) / 100)
    return str(round(amount, 2))
