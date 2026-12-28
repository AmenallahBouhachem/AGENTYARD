class History:
    def __init__(self, content):
        self.states = [content]
        self.position = 0

    def change(self, content):
        self.states.append(content)
        self.position += 1

    def undo(self):
        self.position -= 1

    def redo(self):
        self.position += 1

    def content(self):
        return self.states[self.position]


def run(start, steps):
    """Steps are ["add", shape], ["undo"], ["redo"] or ["clear"]. Returns the list of shapes after each step."""
    history = History(start)
    seen = []
    for step in steps:
        shapes = history.content()
        if step[0] == "add":
            shapes.append(step[1])
            history.change(shapes)
        elif step[0] == "clear":
            shapes.clear()
            history.change(shapes)
        elif step[0] == "undo":
            history.undo()
        else:
            history.redo()
        seen.append(history.content())
    return seen
