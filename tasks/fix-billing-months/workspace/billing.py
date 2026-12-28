from datetime import date


def next_month(day):
    if day.month == 12:
        return date(day.year, 1, day.day)
    return date(day.year, day.month + 1, min(day.day, 30))


def due_dates(start, count):
    """The first `count` payment days after `start`, both as text like 2026-01-31."""
    day = date.fromisoformat(start)
    dates = []
    for _ in range(count):
        day = next_month(day)
        dates.append(day.isoformat())
    return dates
