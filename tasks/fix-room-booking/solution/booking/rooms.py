from booking.overlap import overlaps


class Room:
    def __init__(self, name):
        self.name = name
        self.bookings = []

    def book(self, start, end):
        """Returns whether the room was free and is now booked."""
        if any(overlaps(start, end, *taken) for taken in self.bookings):
            return False
        self.bookings.append((start, end))
        return True
