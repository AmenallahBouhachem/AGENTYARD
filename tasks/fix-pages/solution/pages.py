def page(items, number, size):
    """The items of a page. Pages start at 1. A number below 1 shows the first page, one that is too large shows the last page."""
    count = max(1, -(-len(items) // size))
    number = min(max(number, 1), count)
    start = (number - 1) * size
    return items[start : start + size]


def links(number, count):
    """The page numbers to show: the first, the last, the current one and its neighbours, in order, with "..." wherever numbers are
    left out. If only a single number would be left out, it is shown instead."""
    shown, last = [], 0
    for n in sorted({1, count, *(n for n in (number - 1, number, number + 1) if 1 <= n <= count)}):
        if n - last == 2:
            shown.append(n - 1)
        elif n - last > 2:
            shown.append("...")
        shown.append(n)
        last = n
    return shown
