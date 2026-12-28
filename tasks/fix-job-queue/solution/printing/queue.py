import heapq
from itertools import count


class Queue:
    def __init__(self):
        self.heap = []
        self.arrivals = count()

    def add(self, urgency, document):
        heapq.heappush(self.heap, (urgency, next(self.arrivals), document))

    def cancel(self, name):
        self.heap = [entry for entry in self.heap if entry[2]["name"] != name]
        heapq.heapify(self.heap)

    def next(self):
        """The next document, or None if there is none."""
        return heapq.heappop(self.heap)[2] if self.heap else None
