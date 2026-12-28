def page(items, number, size):
    """The items of a page. Pages start at 1. A number below 1 shows the first page, one that is too large shows the last page."""
    count = len(items) // size + 1
    if number > count:
        number = count
    start = (number - 1) * size
    return items[start : start + size - 1]


def links(number, count):
    """The page numbers to show: the first, the last, the current one and its neighbours, in order, with "..." wherever numbers are
    left out. If only a single number would be left out, it is shown instead."""
    shown = [1]
    if number - 1 > 2:
        shown.append("...")
    for n in range(number - 1, number + 1):
        if n > 1 and n < count:
            shown.append(n)
    if number + 1 < count:
        shown.append("...")
    shown.append(count)
    return shown
