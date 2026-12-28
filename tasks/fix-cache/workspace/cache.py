class Cache:
    """Holds up to `capacity` entries. A new entry pushes out the one that has not been used for the longest time."""

    def __init__(self, capacity, entries={}):
        self.capacity = capacity
        self.entries = entries
        self.order = []

    def get(self, key):
        return self.entries.get(key)

    def put(self, key, value):
        if len(self.entries) > self.capacity:
            oldest = self.order.pop(0)
            del self.entries[oldest]
        self.entries[key] = value
        self.order.append(key)


def replay(capacity, steps):
    """Run steps like ["put", "a", 1] or ["get", "a"] on a new cache. Returns what each get returned, and the keys left at the end."""
    cache, answers = Cache(capacity), []
    for step in steps:
        if step[0] == "put":
            cache.put(step[1], step[2])
        else:
            answers.append(cache.get(step[1]))
    return [answers, sorted(cache.entries)]
