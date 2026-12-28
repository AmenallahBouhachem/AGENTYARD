def price(amount, rate=19):
    """Price with tax, in millimes, rounded down."""
    return amount + amount * rate // 100
