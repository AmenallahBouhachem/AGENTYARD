from calendar import monthrange
from datetime import date


def due_dates(start, count):
    """The first `count` payment days after `start`, both as text like 2026-01-31."""
    first = date.fromisoformat(start)
    dates = []
    for number in range(1, count + 1):
        years, month = divmod(first.month - 1 + number, 12)
        year, month = first.year + years, month + 1
        dates.append(date(year, month, min(first.day, monthrange(year, month)[1])).isoformat())
    return dates
