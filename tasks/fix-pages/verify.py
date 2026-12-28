from checking import call

ten = list(range(1, 11))
for items, number, size, wanted in [
    (ten, 1, 3, [1, 2, 3]),
    (ten, 4, 3, [10]),
    (ten, 9, 3, [10]),
    (ten, 0, 3, [1, 2, 3]),
    (ten, 2, 5, [6, 7, 8, 9, 10]),
    (ten, 3, 5, [6, 7, 8, 9, 10]),
    ([], 1, 5, []),
    ([], 3, 5, []),
]:
    given = call("pages", "page", items, number, size)
    assert given == wanted, f"page({items}, {number}, {size}) gives {given}"
for number, count, wanted in [
    (5, 9, [1, "...", 4, 5, 6, "...", 9]),
    (1, 9, [1, 2, "...", 9]),
    (9, 9, [1, "...", 8, 9]),
    (3, 9, [1, 2, 3, 4, "...", 9]),
    (4, 9, [1, 2, 3, 4, 5, "...", 9]),
    (6, 9, [1, "...", 5, 6, 7, 8, 9]),
    (1, 1, [1]),
    (1, 2, [1, 2]),
    (2, 3, [1, 2, 3]),
    (1, 4, [1, 2, 3, 4]),
]:
    given = call("pages", "links", number, count)
    assert given == wanted, f"links({number}, {count}) gives {given}"
