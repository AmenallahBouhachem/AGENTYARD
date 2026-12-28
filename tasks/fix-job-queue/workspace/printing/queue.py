import heapq


class Queue:
    def __init__(self):
        self.heap = []
        self.cancelled = set()

    def add(self, urgency, document):
        heapq.heappush(self.heap, (urgency, document["name"], document))

    def cancel(self, name):
        self.cancelled.add(name)

    def next(self):
        """The next document, or None if there is none."""
        if not self.heap:
            return None
        document = heapq.heappop(self.heap)[2]
        if document["name"] in self.cancelled:
            document = heapq.heappop(self.heap)[2]
        return document
