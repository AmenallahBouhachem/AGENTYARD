from printing.queue import Queue


def serve(steps):
    """Steps are ["add", urgency, name, pages], ["cancel", name] or ["print"]. Cancelling concerns all documents with this name that are
    waiting at that moment, not later ones. Returns what each print step printed: "name (pages)", or "nothing"."""
    queue = Queue()
    printed = []
    for step in steps:
        if step[0] == "add":
            queue.add(step[1], {"name": step[2], "pages": step[3]})
        elif step[0] == "cancel":
            queue.cancel(step[1])
        else:
            document = queue.next()
            printed.append(f"{document['name']} ({document['pages']})" if document else "nothing")
    return printed
