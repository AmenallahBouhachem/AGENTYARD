from collections import OrderedDict


class Cache:
    """Holds up to `capacity` entries. A new entry pushes out the one that has not been used for the longest time."""

    def __init__(self, capacity):
        self.capacity = capacity
        self.entries = OrderedDict()

    def get(self, key):
        if key in self.entries:
            self.entries.move_to_end(key)
        return self.entries.get(key)

    def put(self, key, value):
        self.entries[key] = value
        self.entries.move_to_end(key)
        while len(self.entries) > self.capacity:
            self.entries.popitem(last=False)


def replay(capacity, steps):
    """Run steps like ["put", "a", 1] or ["get", "a"] on a new cache. Returns what each get returned, and the keys left at the end."""
    cache, answers = Cache(capacity), []
    for step in steps:
        if step[0] == "put":
            cache.put(step[1], step[2])
        else:
            answers.append(cache.get(step[1]))
    return [answers, sorted(cache.entries)]
