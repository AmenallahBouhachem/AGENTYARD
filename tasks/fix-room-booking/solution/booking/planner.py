from booking.rooms import Room


def plan(requests):
    """For each request [room, start, end], whether it could be booked. A request that ends before it starts is refused."""
    rooms = {}
    answers = []
    for name, start, end in requests:
        if name not in rooms:
            rooms[name] = Room(name)
        answers.append(start < end and rooms[name].book(start, end))
    return answers
